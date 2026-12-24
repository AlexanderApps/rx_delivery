"""Rx Delivery from a sale (Sales Invoice, Delivery Note or Sales Order) or a transfer between
branches (a Stock Entry sent through transit), who counts as a pharmacist, and the Rx Home tile."""

import frappe
from frappe import _
from frappe.utils import cint, flt

SOURCES = ("Sales Invoice", "Delivery Note", "Sales Order", "Stock Entry")
OPEN = ("Pending", "Packed")
PHARMACIST_ROLES = ("Rx Care Pharmacist", "Controlled Drugs Officer", "System Manager")
COLD = ("Cold chain", "Frozen")


def is_pharmacist(user: str | None = None) -> bool:
	roles = set(frappe.get_roles(user))
	try:
		from rx_setup.role_variants import with_bases

		roles = with_bases(roles)
	except ImportError:
		pass
	return bool(roles & set(PHARMACIST_ROLES))


def _existing(source_type: str, source: str) -> str | None:
	return frappe.db.get_value(
		"Rx Delivery", {"source_type": source_type, "source": source, "status": ("!=", "Cancelled")}, "name"
	)


def _flags(items) -> tuple[int, int]:
	codes = list({i.item_code for i in items if i.item_code})
	if not codes:
		return 0, 0
	meta = frappe.get_meta("Item")
	fields = ["name"] + [f for f in ("rx_controlled", "rx_storage") if meta.has_field(f)]
	rows = frappe.get_all("Item", {"name": ("in", codes)}, fields)
	controlled = any(cint(r.get("rx_controlled")) for r in rows)
	cold = any(r.get("rx_storage") in COLD for r in rows)
	return int(controlled), int(cold)


def _summary(items) -> str:
	lines = [f"{flt(i.qty):g} {i.uom or ''} × {i.item_name or i.item_code}".replace("  ", " ") for i in items[:12]]
	if len(items) > 12:
		lines.append(_("… and {0} more").format(len(items) - 12))
	return "\n".join(lines)


def _payment(doc) -> tuple[str, float]:
	total = flt(doc.get("rounded_total") or doc.grand_total)
	if doc.doctype == "Sales Invoice":
		due = flt(doc.outstanding_amount)
		return ("Collect on delivery", due) if due > 0 else ("Prepaid", 0)
	if flt(doc.get("per_billed")) >= 100:
		return "Prepaid", 0
	if doc.doctype == "Sales Order":
		# Rx Delivery Settings: tracked only (On account, the default) or the courier collects
		mode = frappe.db.get_single_value("Rx Delivery Settings", "so_payment") or "On account"
		return (mode, total) if mode == "Collect on delivery" else ("On account", 0)
	return "Collect on delivery", total


def _phone(doc) -> str | None:
	return doc.get("contact_mobile") or doc.get("contact_phone") or frappe.db.get_value("Customer", doc.customer, "mobile_no")


@frappe.whitelist()
def create_from(source_type: str, source: str) -> str:
	"""An Rx Delivery for a submitted sale (or the one it already has)."""
	if source_type not in SOURCES:
		frappe.throw(_("Deliveries are made from a Sales Invoice, Delivery Note, Sales Order or a transfer (Stock Entry)."))
	doc = frappe.get_doc(source_type, source)
	doc.check_permission("read")
	frappe.has_permission("Rx Delivery", "create", throw=True)
	if doc.docstatus != 1:
		frappe.throw(_("Submit the {0} first.").format(_(source_type)))
	if doc.get("is_return"):
		frappe.throw(_("A return isn't delivered."))
	if source_type == "Stock Entry" and not (doc.purpose == "Material Transfer" and doc.add_to_transit):
		frappe.throw(_("Only a transfer sent through transit (Add to Transit) is delivered."))
	if found := _existing(source_type, source):
		return found
	d = frappe.get_doc(build_transfer(doc) if source_type == "Stock Entry" else build(doc))
	d.insert()
	return d.name


def build(doc) -> dict:
	"""An Rx Delivery's values from a submitted sale."""
	source_type, source = doc.doctype, doc.name
	payment, collect = _payment(doc)
	fee_item = frappe.db.get_single_value("Rx Delivery Settings", "fee_item")
	items = [i for i in doc.items if not fee_item or i.item_code != fee_item]  # the fee isn't a thing to carry
	controlled, cold = _flags(items)
	last = frappe.get_all(
		"Rx Delivery",
		{"customer": doc.customer, "status": ("!=", "Cancelled")},
		["address", "gps_code", "landmark", "zone", "latitude", "longitude", "phone"],
		order_by="creation desc",
		limit=1,
	)
	last = last[0] if last else {}
	address = doc.get("shipping_address_name") or doc.get("customer_address") or last.get("address")
	same_place = address and address == last.get("address")
	return {
			"doctype": "Rx Delivery",
			"customer": doc.customer,
			"company": doc.company,
			"source_type": source_type,
			"source": source,
			"warehouse": items[0].get("warehouse") if items else doc.get("set_warehouse"),
			"posting_date": doc.get("posting_date") or doc.get("transaction_date"),
			"address": address,
			"gps_code": last.get("gps_code") if same_place else None,
			"landmark": last.get("landmark") if same_place else None,
			"latitude": last.get("latitude") if same_place else None,
			"longitude": last.get("longitude") if same_place else None,
			"zone": last.get("zone") if same_place else None,
			"phone": _phone(doc) or last.get("phone"),
			"payment": payment,
			"amount_to_collect": collect,
			"grand_total": flt(doc.get("rounded_total") or doc.grand_total),
			"currency": doc.currency,
			"items_summary": _summary(items),
			"controlled": controlled,
			"cold_chain": cold,
		}


def build_transfer(doc) -> dict:
	"""An Rx Delivery's values from stock sent to another branch: the branch is the "customer"
	(its name, shop address and phone, from the app that knows branches: hook
	rx_delivery_transfer_destination), nothing to collect."""
	dest = {}
	for fn in frappe.get_hooks("rx_delivery_transfer_destination"):
		dest = frappe.get_attr(fn)(doc) or {}
		if dest:
			break
	items = list(doc.items)
	target = next((i.t_warehouse for i in items if i.t_warehouse), doc.get("to_warehouse"))
	controlled, cold = _flags(items)
	return {
		"doctype": "Rx Delivery",
		"customer": None,
		"customer_name": dest.get("name") or target,
		"company": doc.company,
		"source_type": "Stock Entry",
		"source": doc.name,
		"warehouse": next((i.s_warehouse for i in items if i.s_warehouse), doc.get("from_warehouse")),
		"posting_date": doc.posting_date,
		"address": dest.get("address"),
		"phone": dest.get("phone"),
		"payment": "Prepaid",  # nothing to collect
		"amount_to_collect": 0,
		"grand_total": 0,
		"currency": frappe.get_cached_value("Company", doc.company, "default_currency"),
		"items_summary": _summary(items),
		"controlled": controlled,
		"cold_chain": cold,
	}


# ---- Rx Home --------------------------------------------------------------------------------
def show_tile(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Rx Delivery", "read", user=user))


def _scope(user: str | None) -> list[str] | None:
	"""The warehouses of the person's branches (rx_setup); None: every branch."""
	if "rx_setup" not in frappe.get_installed_apps():
		return None
	from rx_setup.scope import warehouses

	return warehouses(user)


def waiting(user: str | None = None) -> tuple[int, int]:
	"""(waiting for a courier, not delivered: to decide) at the person's branches. Waiting: open
	with no trip, or its trip cancelled. Counted as rx_ui's Deliveries badge counts them."""
	whs = _scope(user)
	where = "" if whs is None else " and (ifnull(d.warehouse, '') = '' or d.warehouse in %(whs)s)"
	courier, failed = frappe.db.sql(
		f"""select
			sum(d.status in %(open)s and (ifnull(d.trip, '') = ''
				or exists (select 1 from `tabDelivery Trip` t where t.name = d.trip and t.docstatus = 2))),
			sum(d.status = 'Failed')
		from `tabRx Delivery` d where d.docstatus < 2{where}""",
		{"open": OPEN, "whs": tuple(whs or ()) or ("",)},
	)[0]
	return cint(courier), cint(failed)


def badge(user: str | None = None) -> dict | None:
	courier, failed = waiting(user)
	if not courier + failed:
		return None
	parts = [_("{0} waiting for a courier").format(courier)] if courier else []
	parts += [_("{0} not delivered: decide what's next").format(failed)] if failed else []
	return {"count": courier + failed, "tone": "orange", "title": " · ".join(parts)}
