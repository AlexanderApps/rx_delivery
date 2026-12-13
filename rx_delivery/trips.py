"""Deliveries on ERPNext's Delivery Trip. Each stop links its Rx Delivery (Delivery Stop's
rx_delivery), so trips, drivers, vehicles and route planning stay ERPNext's own:
  draft trip   the deliveries are on it (off the dispatch board); taken off, they're back
  submitted    out for delivery (a controlled-drug order must be checked by a pharmacist first)
  stop visited delivered
  cancelled    what wasn't delivered goes back on the board (a discarded draft too)"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime

from rx_delivery.delivery import OPEN

FIELD = "rx_delivery"


def ensure_fields() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(
		{
			"Delivery Stop": [
				{
					"fieldname": FIELD,
					"fieldtype": "Link",
					"label": "Rx Delivery",
					"options": "Rx Delivery",
					"insert_after": "delivery_note",
					"read_only": 1,
					"in_list_view": 1,
					"columns": 2,
				}
			]
		},
		update=True,
	)


def _ours(trip) -> list[str]:
	return [s.get(FIELD) for s in trip.delivery_stops if s.get(FIELD)]


def _courier(trip) -> str | None:
	return frappe.db.get_value("Rx Courier", {"driver": trip.driver}, "name") if trip.driver else None


def _release(names, back=True) -> None:
	for name in names:
		d = frappe.db.get_value("Rx Delivery", name, ["status", "packed_at"], as_dict=True)
		if not d:
			continue
		values = {"trip": None, "courier": None}
		if back and d.status == "Out for delivery":
			values.update(status="Packed" if d.packed_at else "Pending", out_at=None)
		frappe.db.set_value("Rx Delivery", name, values)


# ---- Delivery Trip events -------------------------------------------------------------------
def validate(trip, method=None) -> None:
	names = _ours(trip)
	if len(names) != len(set(names)):
		frappe.throw(_("A delivery is on this trip twice."))
	if not names:
		return
	rows = frappe.get_all("Rx Delivery", {"name": ("in", names)}, ["name", "status", "trip"])
	for r in rows:
		if r.trip and r.trip != trip.name and frappe.db.get_value("Delivery Trip", r.trip, "docstatus") != 2:
			frappe.throw(_("{0} is already on Delivery Trip {1}.").format(r.name, r.trip))
		if trip.docstatus == 0 and r.status not in OPEN and r.trip != trip.name:
			frappe.throw(_("{0} is {1}: it can't go on a trip.").format(r.name, _(r.status)))


def on_update(trip, method=None) -> None:
	"""A draft trip holds its deliveries; one taken off goes back on the board."""
	names = set(_ours(trip))
	courier = _courier(trip)
	for name in names:
		frappe.db.set_value("Rx Delivery", name, {"trip": trip.name, "courier": courier})
	gone = frappe.get_all("Rx Delivery", {"trip": trip.name, "name": ("not in", list(names) or [""])}, pluck="name")
	_release(gone)


def before_submit(trip, method=None) -> None:
	names = _ours(trip)
	if not names:
		return
	unchecked = frappe.get_all(
		"Rx Delivery", {"name": ("in", names), "controlled": 1, "checked_by": ("is", "not set")}, pluck="name"
	)
	if unchecked:
		frappe.throw(
			_("A pharmacist must check these controlled-drug deliveries before they leave: {0}").format(", ".join(unchecked))
		)


def on_submit(trip, method=None) -> None:
	when = get_datetime(trip.departure_time) if trip.departure_time else now_datetime()
	for name in _ours(trip):
		frappe.db.set_value("Rx Delivery", name, {"status": "Out for delivery", "out_at": when, "trip": trip.name, "courier": _courier(trip)})


def on_update_after_submit(trip, method=None) -> None:
	"""A stop ticked Visited is delivered (the driver page adds the proof)."""
	for s in trip.delivery_stops:
		name = s.get(FIELD)
		if not name or not s.visited:
			continue
		if frappe.db.get_value("Rx Delivery", name, "status") == "Out for delivery":
			frappe.db.set_value("Rx Delivery", name, {"status": "Delivered", "delivered_at": now_datetime()})


def on_discard(trip, method=None) -> None:
	"""A draft trip discarded (Frappe's Discard / Cancel on a draft: docstatus 2 without
	on_cancel): its deliveries go back on the board, as from a cancelled trip."""
	_back_on_board(trip, _("Delivery Trip {0} was discarded: back on the dispatch board."))


def on_cancel(trip, method=None) -> None:
	"""What wasn't delivered goes back on the dispatch board, with a line in its timeline."""
	_back_on_board(trip, _("Delivery Trip {0} was cancelled: back on the dispatch board."))


def _back_on_board(trip, note: str) -> None:
	back = [n for n in _ours(trip) if frappe.db.get_value("Rx Delivery", n, "status") in ("Out for delivery", *OPEN)]
	_release([n for n in back if frappe.db.get_value("Rx Delivery", n, "status") == "Out for delivery"])
	frappe.db.sql(
		"update `tabRx Delivery` set trip=null, courier=null where trip=%s and status in ('Pending','Packed')", trip.name
	)
	for name in back:
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Info",
				"reference_doctype": "Rx Delivery",
				"reference_name": name,
				"content": note.format(trip.name),
			}
		).insert(ignore_permissions=True)


def heal_cancelled() -> list[str]:
	"""Deliveries still on a cancelled trip and not done (Out for delivery, Pending, Packed):
	back on the dispatch board, as cancelling the trip should have left them. Safe to run
	any time; the board queues it (one job at a time) when it finds any, and after_migrate
	runs it."""
	rows = frappe.db.sql(
		"""select d.name, d.trip from `tabRx Delivery` d join `tabDelivery Trip` t on t.name = d.trip
		where t.docstatus = 2 and d.status in ('Out for delivery', 'Pending', 'Packed')""",
		as_dict=True,
	)
	done = []
	for r in rows:
		# locked and checked again: something else may have put it back meanwhile
		if frappe.db.sql("select trip from `tabRx Delivery` where name=%s for update", r.name)[0][0] != r.trip:
			continue
		done.append(r.name)
		_release([r.name])
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Info",
				"reference_doctype": "Rx Delivery",
				"reference_name": r.name,
				"content": _("Delivery Trip {0} was cancelled: back on the dispatch board.").format(r.trip),
			}
		).insert(ignore_permissions=True)
	return done


@frappe.whitelist()
def cancelled_notice(trip: str) -> dict:
	"""After a trip is cancelled: the stops that came off the courier's run, and a WhatsApp
	message to tell them (a courier already on the road doesn't see the trip go)."""
	from rx_delivery.driver import wa_number

	t = frappe.get_doc("Delivery Trip", trip)
	t.check_permission("read")
	names = _ours(t)
	rows = frappe.get_all(
		"Rx Delivery", {"name": ("in", names or [""]), "status": ("in", OPEN)}, ["name", "customer_name"], order_by="name"
	)
	c = frappe.db.get_value("Rx Courier", {"driver": t.driver}, ["courier_name", "phone", "whatsapp"], as_dict=True) if t.driver else None
	order = {n: i for i, n in enumerate(names)}
	rows.sort(key=lambda r: order.get(r.name, 0))
	lines = [_("Run {0} is cancelled. Don't deliver these; bring them back to the pharmacy:").format(t.name)]
	lines += [f"- {r.name} · {r.customer_name}" for r in rows]
	return {
		"courier": (c or {}).get("courier_name") or t.get("driver_name"),
		"phone": wa_number((c or {}).get("whatsapp") or (c or {}).get("phone")) if c else "",
		"stops": rows,
		"text": "\n".join(lines),
	}


def on_trash(trip, method=None) -> None:
	_release(frappe.get_all("Rx Delivery", {"trip": trip.name}, pluck="name"))


# ---- the dispatch board's "Create trip" --------------------------------------------------------
@frappe.whitelist()
def make_trip(deliveries, courier: str, departure_time: str | None = None) -> str:
	"""A draft Delivery Trip for the courier with the deliveries as stops, in the given order."""
	names = frappe.parse_json(deliveries) if isinstance(deliveries, str) else deliveries
	if not names:
		frappe.throw(_("Pick the deliveries for the trip."))
	frappe.has_permission("Delivery Trip", "create", throw=True)
	c = frappe.get_doc("Rx Courier", courier)
	if c.disabled:
		frappe.throw(_("{0} is disabled.").format(c.courier_name))
	if not c.driver or not c.vehicle:
		c.save()  # makes the Driver and the Vehicle
	rows = {r.name: r for r in frappe.get_all("Rx Delivery", {"name": ("in", names)}, ["*"])}
	companies = {r.company for r in rows.values()}
	if len(companies) > 1:
		frappe.throw(_("A trip is for one company."))
	stops, missing = [], []
	for name in names:
		d = rows.get(name)
		if not d:
			frappe.throw(_("Delivery {0} not found.").format(name))
		if d.status not in OPEN or d.trip:
			frappe.throw(_("{0} is {1}{2}.").format(name, _(d.status), _(" on {0}").format(d.trip) if d.trip else ""))
		if not d.address:
			missing.append(name)
			continue
		extra = [d.items_summary and d.items_summary.replace("\n", "; "), d.landmark, d.gps_code and f"GPS {d.gps_code}"]
		if d.payment == "Collect on delivery" and flt(d.amount_to_collect):
			extra.append(_("collect {0}").format(frappe.format_value(d.amount_to_collect, {"fieldtype": "Currency", "options": d.currency})))
		stops.append(
			{
				"customer": d.customer,
				"address": d.address,
				"delivery_note": d.source if d.source_type == "Delivery Note" else None,
				"grand_total": flt(d.grand_total),
				"lat": d.latitude,
				"lng": d.longitude,
				"details": " · ".join(x for x in extra if x),
				FIELD: name,
			}
		)
	if missing:
		frappe.throw(_("Give these deliveries an address first: {0}").format(", ".join(missing)))
	trip = frappe.get_doc(
		{
			"doctype": "Delivery Trip",
			"company": companies.pop(),
			"driver": c.driver,
			"vehicle": c.vehicle,
			"departure_time": departure_time or now_datetime(),
			"delivery_stops": stops,
		}
	)
	trip.insert()
	return trip.name
