"""Deliveries from the till (POS Next). The Deliver button (public/js/rx_delivery_pos.js) keeps
the address, zone and fee with the cart, puts the fee on it as a line, and sends the details
with the sale in Sales Invoice.rx_delivery_info, online or synced later from offline. When the
sale is submitted, its Rx Delivery is made. A sale paid (partly) by Pay on Delivery always gets
one, with or without details, so it can't be missed on the dispatch board."""

import json

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt

from rx_delivery.delivery import _existing, build

SETTINGS = "Rx Delivery Settings"
INFO = "rx_delivery_info"
KEEP = ("phone", "whatsapp", "zone", "fee", "gps_code", "landmark", "notes")


def ensure_fields() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(
		{
			"Sales Invoice": [
				{
					"fieldname": INFO,
					"fieldtype": "Long Text",
					"label": "Delivery Details (from the till)",
					"insert_after": "remarks",
					"hidden": 1,
					"no_copy": 1,
					"print_hide": 1,
					"report_hide": 1,
				}
			]
		},
		update=True,
	)


def settings():
	return frappe.get_cached_doc(SETTINGS)


# ---- the till ------------------------------------------------------------------------------------
@frappe.whitelist()
def till_options(pos_profile: str | None = None) -> dict:
	"""What the Deliver button needs (the till keeps a copy for offline use)."""
	if pos_profile:
		frappe.has_permission("POS Profile", "read", pos_profile, throw=True)
	s = settings()
	if not cint(s.at_till):
		return {"enabled": False}
	company = frappe.db.get_value("POS Profile", pos_profile, "company") if pos_profile else None
	zf = {"disabled": 0}
	zones = [
		z
		for z in frappe.get_all("Rx Delivery Zone", zf, ["name", "company", "fee", "fee_per_km", "areas"], order_by="name")
		if not z.company or not company or z.company == company
	]
	item = frappe.db.get_value("Item", s.fee_item, ["item_code", "item_name", "stock_uom"], as_dict=True) if s.fee_item else None
	return {
		"enabled": True,
		"zones": zones,
		"fee_item": item,
		"pay_on_delivery": s.pay_on_delivery,
		"city": s.city or "",
		"cc": cstr(s.country_code or "").strip("+ "),
	}


WAITING = ("Pending", "Packed")
NOT_DONE = ("Failed", "Returned")


@frappe.whitelist()
def till_deliveries(pos_profile: str, date: str | None = None) -> dict:
	"""The Deliveries panel at the till: deliveries of this till's sales on a day (today by
	default), newest first, and how many are still to go out or on the road (today)."""
	from frappe.utils import getdate, today

	frappe.has_permission("POS Profile", "read", pos_profile, throw=True)
	day = getdate(date or today())
	rows = frappe.db.sql(
		"""select d.name, d.status, d.customer_name, d.phone, d.courier, d.payment, d.amount_to_collect,
			d.collected_amount, d.collected_method, d.currency, d.zone, d.fee, d.creation, d.out_at,
			d.delivered_at, d.failed_at, d.failure_reason, d.received_by, d.source, d.trip, d.address,
			d.controlled, d.checked_by
		from `tabRx Delivery` d join `tabSales Invoice` si on si.name = d.source
		where d.source_type = 'Sales Invoice' and si.pos_profile = %s and si.posting_date = %s and d.status != 'Cancelled'
		order by d.creation desc""",
		(pos_profile, day),
		as_dict=True,
	)
	names = {r.courier for r in rows if r.courier}
	couriers = dict(frappe.get_all("Rx Courier", {"name": ("in", list(names) or [""])}, ["name", "courier_name"], as_list=True))
	for r in rows:
		r.courier_name = couriers.get(r.courier) or r.courier
	counts = {
		"all": len(rows),
		"waiting": sum(r.status in WAITING for r in rows),
		"out": sum(r.status == "Out for delivery" for r in rows),
		"delivered": sum(r.status == "Delivered" for r in rows),
		"not_done": sum(r.status in NOT_DONE for r in rows),
	}
	for r in rows:
		# what stops a waiting delivery going out from the till (the dispatch board says the same)
		r.blocked = (
			(_("On trip {0}").format(r.trip) if r.trip else None)
			or (_("No address") if not r.address else None)
			or (_("Pharmacist check needed") if r.controlled and not r.checked_by else None)
		)
		for k in ("address", "checked_by"):
			r.pop(k)
	return {"date": str(day), "rows": rows, "counts": counts, "dispatch": _dispatch()}


def _dispatch() -> dict | None:
	"""Sending deliveries out from the till: for whoever may make and submit Delivery Trips."""
	if not (frappe.has_permission("Delivery Trip", "create") and frappe.has_permission("Delivery Trip", "submit")):
		return None
	return {"couriers": frappe.get_all("Rx Courier", {"disabled": 0}, ["name", "courier_name", "kind", "records", "user"], order_by="courier_name")}


@frappe.whitelist(methods=["POST"])
def send_out(deliveries, courier: str) -> dict:
	"""From the till: a Delivery Trip for the courier with these deliveries, submitted (they're
	out for delivery). The same checks as the dispatch board (address, pharmacist check for
	controlled drugs, not on another trip)."""
	from rx_delivery.trips import make_trip

	names = frappe.parse_json(deliveries) if isinstance(deliveries, str) else deliveries
	frappe.has_permission("Delivery Trip", "submit", throw=True)
	trip = frappe.get_doc("Delivery Trip", make_trip(names, courier))
	trip.submit()
	c = frappe.db.get_value("Rx Courier", courier, ["courier_name", "records", "user"], as_dict=True)
	return {"trip": trip.name, "courier": c.courier_name, "records": c.records, "login": bool(c.user), "stops": len(names)}


@frappe.whitelist()
def last_for(customer: str) -> dict:
	"""The customer's last delivery details, to fill the Deliver form."""
	frappe.has_permission("Customer", "read", customer, throw=True)
	rows = frappe.get_all(
		"Rx Delivery",
		{"customer": customer, "status": ("!=", "Cancelled")},
		["address", "address_display", "gps_code", "landmark", "zone", "phone", "whatsapp"],
		order_by="creation desc",
		limit=1,
	)
	if rows:
		r = rows[0]
		r.address_text = (r.pop("address_display") or "").replace("<br>", "\n").strip()
		return r
	return {"phone": frappe.db.get_value("Customer", customer, "mobile_no")}


# ---- the sale ------------------------------------------------------------------------------------
def on_submit(doc, method=None) -> None:
	"""Sales Invoice on_submit: its Rx Delivery, never at the cost of the sale."""
	if doc.get("is_return"):
		return
	info = _info(doc)
	pod = _pay_on_delivery(doc)
	if info is None and not pod:
		return
	if _existing("Sales Invoice", doc.name):
		return
	frappe.db.savepoint("rx_delivery_pos")
	try:
		make(doc, info or {}, pod)
	except Exception:  # noqa: BLE001 -- the sale stands; the error is logged for the dispatcher
		frappe.db.rollback(save_point="rx_delivery_pos")
		frappe.log_error(title=_("Rx Delivery: couldn't make the delivery for {0}").format(doc.name))


def _info(doc) -> dict | None:
	raw = doc.get(INFO)
	if not raw:
		return None
	try:
		v = json.loads(raw) if isinstance(raw, str) else raw
		return v if isinstance(v, dict) else None
	except ValueError:
		return None


def _pay_on_delivery(doc) -> float:
	mode = settings().pay_on_delivery
	return sum(flt(p.amount) for p in doc.get("payments") or [] if mode and p.mode_of_payment == mode)


def make(doc, info: dict, pod: float = 0) -> str:
	values = build(doc)
	for k in KEEP:
		if info.get(k) not in (None, ""):
			values[k] = info[k]
	if info.get("fee") in (0, "0"):
		values["fee"] = 0
	if info.get("cold_chain"):
		values["cold_chain"] = 1
	address = info.get("address")
	if address and not frappe.db.exists("Dynamic Link", {"parenttype": "Address", "parent": address, "link_doctype": "Customer", "link_name": doc.customer}):
		address = None
	if not address and cstr(info.get("address_text")).strip():
		address = _address(doc, info)
	if address:
		values["address"] = address
	due = flt(doc.get("outstanding_amount"))
	if pod or due > 0:
		values["payment"], values["amount_to_collect"] = "Collect on delivery", flt(pod) + max(due, 0)
	else:
		values["payment"], values["amount_to_collect"] = "Prepaid", 0
	d = frappe.get_doc(values)
	d.flags.ignore_permissions = True
	d.insert()
	return d.name


def _address(doc, info: dict) -> str:
	lines = [x.strip() for x in cstr(info.get("address_text")).splitlines() if x.strip()]
	first = (lines[0] if lines else _("Delivery address"))[:140]
	rest = ", ".join(lines[1:])[:140] or None
	country = frappe.get_cached_value("Company", doc.company, "country") or "Ghana"
	a = frappe.get_doc(
		{
			"doctype": "Address",
			"address_title": doc.customer_name or doc.customer,
			"address_type": "Shipping",
			"address_line1": first,
			"address_line2": rest,
			"city": cstr(info.get("city")).strip() or settings().city or info.get("zone") or "-",
			"country": country,
			"phone": info.get("phone"),
			"links": [{"link_doctype": "Customer", "link_name": doc.customer}],
		}
	)
	a.flags.ignore_permissions = True
	a.insert()
	return a.name


# ---- Set Up for the Till -------------------------------------------------------------------------
FEE_ITEM = "DELIVERY-FEE"
MODE = "Pay on Delivery"
ACCOUNT = "Pay on Delivery Clearing"


@frappe.whitelist()
def set_up() -> list[str]:
	"""Make what the till needs and isn't there; says what it made."""
	frappe.only_for(("System Manager", "Rx Dispatcher"))
	done, s = [], frappe.get_single(SETTINGS)
	if not s.fee_item:
		if not frappe.db.exists("Item", FEE_ITEM):
			group = next((g for g in ("Services", "Service") if frappe.db.exists("Item Group", g)), None) or frappe.db.get_value(
				"Item Group", {"is_group": 0}, "name"
			)
			uom = next((u for u in ("Nos", "Unit") if frappe.db.exists("UOM", u)), None)
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": FEE_ITEM,
					"item_name": _("Delivery Fee"),
					"item_group": group,
					"stock_uom": uom,
					"is_stock_item": 0,
					"is_sales_item": 1,
					"is_purchase_item": 0,
					"include_item_in_manufacturing": 0,
					"description": _("Delivery fee (Rx Delivery)"),
				}
			).insert(ignore_permissions=True)
			done.append(_("Made the item {0}").format(FEE_ITEM))
		s.fee_item = FEE_ITEM
	if not s.pay_on_delivery:
		if not frappe.db.exists("Mode of Payment", MODE):
			frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": MODE, "type": "General", "enabled": 1}).insert(
				ignore_permissions=True
			)
			done.append(_("Made the payment mode {0}").format(MODE))
		s.pay_on_delivery = MODE
	if not s.cash_mode:
		s.cash_mode = next((m for m in ("Cash",) if frappe.db.exists("Mode of Payment", m)), None)
		if s.cash_mode:
			done.append(_("Couriers' cash goes to {0}").format(s.cash_mode))
	if not s.momo_mode:
		s.momo_mode = next((m for m in ("Mobile Money", "MoMo", "Mobile Money (MoMo)") if frappe.db.exists("Mode of Payment", m)), None)
		if s.momo_mode:
			done.append(_("Couriers' MoMo goes to {0}").format(s.momo_mode))
	s.save(ignore_permissions=True)
	mop = frappe.get_doc("Mode of Payment", s.pay_on_delivery)
	have = {a.company for a in mop.accounts}
	for company in frappe.get_all("Company", pluck="name"):
		if company in have:
			continue
		acc = _clearing_account(company)
		if acc:
			mop.append("accounts", {"company": company, "default_account": acc})
			done.append(_("{0}: account {1}").format(company, acc))
	mop.save(ignore_permissions=True)
	for name in frappe.get_all("POS Profile", {"disabled": 0}, pluck="name"):
		p = frappe.get_doc("POS Profile", name)
		if any(r.mode_of_payment == s.pay_on_delivery for r in p.payments):
			continue
		p.append("payments", {"mode_of_payment": s.pay_on_delivery, "default": 0})
		p.flags.ignore_permissions = True
		try:
			p.save()
			done.append(_("Added {0} to {1}").format(s.pay_on_delivery, name))
		except frappe.ValidationError as e:
			done.append(_("Couldn't add it to {0}: {1}").format(name, cstr(e)))
	return done


def _clearing_account(company: str) -> str | None:
	abbr = frappe.get_cached_value("Company", company, "abbr")
	name = f"{ACCOUNT} - {abbr}"
	if frappe.db.exists("Account", name):
		return name
	parent = frappe.db.get_value(
		"Account", {"company": company, "is_group": 1, "root_type": "Asset", "account_name": ("in", ("Current Assets", "Application of Funds (Assets)"))}, "name", order_by="lft desc"
	) or frappe.db.get_value("Account", {"company": company, "is_group": 1, "root_type": "Asset"}, "name", order_by="lft desc")
	if not parent:
		return None
	frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": ACCOUNT,
			"company": company,
			"parent_account": parent,
			"is_group": 0,
			"root_type": "Asset",
			# a payment mode's account must be Bank, Cash or Receivable: cash couriers carry until cash-up
			"account_type": "Cash",
			"account_currency": frappe.get_cached_value("Company", company, "default_currency"),
		}
	).insert(ignore_permissions=True)
	return name


def boot_session(bootinfo) -> None:
	if frappe.session.user != "Guest" and frappe.db.exists("DocType", SETTINGS):
		bootinfo["rx_delivery"] = {
			"cc": cstr(frappe.db.get_single_value(SETTINGS, "country_code") or "").strip("+ "),
			"ask_code": cint(frappe.db.get_single_value(SETTINGS, "ask_code")),
		}
