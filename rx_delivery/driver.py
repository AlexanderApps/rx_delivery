"""Recording a run: the driver page (www/rx-driver) for couriers who tick their own stops off,
the same Delivered / Failed for staff recording a third party's run, Try again and Returned for
what wasn't delivered, and the run as a WhatsApp handover note.

Who may record a delivery: the courier it's out with (their User on Rx Courier, role Rx
Courier), staff who can edit Rx Delivery, or whoever holds the trip's run link (run_link.py:
the same page without an account)."""

import base64
import re

import frappe
from frappe import _
from frappe.utils import cint, cstr, flt, get_url, now_datetime

from rx_delivery.delivery import OPEN
from rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery import ask_code


def messages_text(kind, d):
	from rx_delivery.messages import text

	return text(kind, frappe._dict(d))

COURIER_ROLE = "Rx Courier"
REASONS = ("Not home", "Wrong address", "Refused", "Couldn't pay", "Unreachable", "Other")
METHODS = ("Cash", "MoMo", "Not collected")
MAX_IMAGE = 4 * 1024 * 1024
CODE_TRIES = 5  # wrong codes a courier may enter for one delivery (a day); staff aren't limited


def home_page(user: str | None = None) -> str | None:
	"""Frappe's get_website_user_home_page hook (it's asked for every logged-in user's home page):
	the driver page for a courier with a website login, None for everyone else (desk users keep
	their default app or /desk)."""
	user = user or frappe.session.user
	if user in ("Guest", "Administrator"):
		return None
	if frappe.get_cached_value("User", user, "user_type") != "Website User":
		return None
	return "rx-driver" if COURIER_ROLE in frappe.get_roles(user) else None


def courier_of(user: str | None = None) -> str | None:
	user = user or frappe.session.user
	if user == "Guest":
		return None
	return frappe.db.get_value("Rx Courier", {"user": user, "disabled": 0}, "name")


def _check(d) -> None:
	"""The courier it's out with, or staff who can edit deliveries."""
	if frappe.has_permission("Rx Delivery", "write", d.name):
		return
	mine = courier_of()
	if not mine or d.courier != mine:
		frappe.throw(_("This delivery isn't on your run."), frappe.PermissionError)


def address_text(html: str | None, landmark: str | None = None) -> str:
	"""An Address display as one tidy line, without the landmark again."""
	parts = [p.strip() for p in re.sub(r"<[^>]+>", ",", cstr(html).replace("<br>", ",")).split(",")]
	seen, out = set(), []
	for p in parts:
		if p and p.lower() not in seen and p.lower() != cstr(landmark).strip().lower():
			seen.add(p.lower())
			out.append(p)
	return ", ".join(out)


def wa_number(phone: str | None) -> str:
	"""The first number in the field, in wa.me's form (rx_delivery.phones)."""
	from rx_delivery import phones

	return phones.wa(phone, cstr(frappe.db.get_single_value("Rx Delivery Settings", "country_code")))


# ---- the driver page ------------------------------------------------------------------------
STOP_FIELDS = [
	"name", "status", "customer_name", "phone", "whatsapp", "address_display", "landmark", "gps_code", "latitude",
	"longitude", "payment", "amount_to_collect", "currency", "controlled", "cold_chain", "notes", "items_summary",
	"fee", "received_by", "collected_amount", "collected_method", "failure_reason", "driver_items",
]  # fmt: skip


def items_shown() -> bool:
	"""Rx Delivery Settings' "Show Items on the Driver Page" (on unless unticked)."""
	v = frappe.db.get_single_value("Rx Delivery Settings", "driver_items")
	return True if v is None else bool(cint(v))


@frappe.whitelist()
def my_runs() -> dict:
	"""The courier's trips under way (submitted), and today's finished ones; stops in order."""
	name = courier_of()
	if not name:
		frappe.throw(_("Your account isn't linked to a courier. Ask the pharmacy to add you on Rx Courier."), frappe.PermissionError)
	c = frappe.db.get_value("Rx Courier", name, ["courier_name", "driver", "phone"], as_dict=True)
	from frappe.utils import add_days, getdate, today

	trips = frappe.get_all(
		"Delivery Trip",
		{"driver": c.driver, "docstatus": 1, "status": ("!=", "Cancelled"), "departure_time": (">=", add_days(today(), -2))},
		["name", "departure_time", "status", "company"],
		order_by="departure_time asc",
	)
	# under way, and today's finished ones (so a finished run doesn't vanish)
	trips = [t for t in trips if t.status != "Completed" or getdate(t.departure_time) == getdate(today())]
	for t in trips:
		trip_stops(t, name)
	return {"courier": c.courier_name, "trips": trips, "reasons": REASONS, "methods": METHODS}


def trip_stops(t, courier: str | None):
	"""The trip's stops for the driver page, in order (t gets .stops and .company_name)."""
	show_items = items_shown()
	stops = frappe.get_all(
		"Delivery Stop", {"parent": t.name, "parenttype": "Delivery Trip"}, ["idx", "rx_delivery", "details"], order_by="idx asc"
	)
	names = [s.rx_delivery for s in stops if s.rx_delivery]
	rows = {r.name: r for r in frappe.get_all("Rx Delivery", {"name": ("in", names or [""])}, STOP_FIELDS)}
	# whether to ask for the customer's code (never the code itself)
	coded = set(frappe.get_all("Rx Delivery", {"name": ("in", names or [""]), "delivery_code": ("is", "set")}, pluck="name")) if ask_code() else set()
	t.stops = []
	for s in stops:
		r = rows.get(s.rx_delivery)
		if not r:
			continue
		r.address_text = address_text(r.pop("address_display"), r.landmark)
		r.wa = wa_number(r.whatsapp or r.phone)
		r.idx = s.idx
		r.needs_code = r.name in coded
		# what's in it: per delivery, else the settings (the package's label number is always shown)
		if not ({"Show": True, "Hide": False}.get(r.pop("driver_items") or "", show_items)):
			r.items_summary = None
		r.on_way = messages_text("on_way", {**r, "courier": courier, "company": t.company})
		t.stops.append(r)
	t.company_name = frappe.get_cached_value("Company", t.company, "company_name")
	return t


# ---- recording ------------------------------------------------------------------------------
def _attach(d, data_url: str | None, label: str) -> str | None:
	if not data_url:
		return None
	m = re.match(r"^data:image/(png|jpe?g|webp);base64,(.+)$", cstr(data_url), re.S)
	if not m:
		frappe.throw(_("The {0} isn't a picture.").format(_(label)))
	content = base64.b64decode(m.group(2))
	if len(content) > MAX_IMAGE:
		frappe.throw(_("The {0} is too large.").format(_(label)))
	ext = "jpg" if m.group(1).startswith("jp") else m.group(1)
	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{d.name}-{label}.{ext}",
			"attached_to_doctype": "Rx Delivery",
			"attached_to_name": d.name,
			"is_private": 1,
			"content": content,
		}
	)
	f.flags.ignore_permissions = True
	f.insert()
	return f.file_url


def _visit(d) -> None:
	"""Tick the trip's stop Visited (ERPNext completes the trip when all are)."""
	if not d.trip or frappe.db.get_value("Delivery Trip", d.trip, "docstatus") != 1:
		return
	trip = frappe.get_doc("Delivery Trip", d.trip)
	for s in trip.delivery_stops:
		if s.get("rx_delivery") == d.name and not s.visited:
			s.visited = 1
			trip.flags.ignore_permissions = True
			trip.save()
			return


@frappe.whitelist()
def delivered(
	name: str,
	received_by: str | None = None,
	collected_amount: float | None = None,
	collected_method: str | None = None,
	id_checked: int = 0,
	photo: str | None = None,
	signature: str | None = None,
	lat: float | None = None,
	lng: float | None = None,
	code: str | None = None,
) -> str:
	d = frappe.get_doc("Rx Delivery", name)
	_check(d)
	return record_delivered(d, received_by, collected_amount, collected_method, id_checked, photo, signature, lat, lng, code)


def record_delivered(
	d, received_by=None, collected_amount=None, collected_method=None, id_checked=0, photo=None, signature=None,
	lat=None, lng=None, code=None, via: str | None = None,
) -> str:
	"""Delivered, once who may record it is settled. via: the courier, when recorded with the
	run link (no user to put in Recorded By)."""
	name = d.name
	if d.status == "Delivered":
		return d.status  # sent twice (the page retries when offline)
	if d.status != "Out for delivery":
		frappe.throw(_("{0} is {1}, not out for delivery.").format(name, _(d.status)))
	without_code = _check_code(d, code)
	received_by = cstr(received_by).strip()
	if d.controlled and (not received_by or not cint(id_checked)):
		frappe.throw(_("Controlled drugs: check the recipient's ID and write their name."))
	if d.payment == "Collect on delivery" and flt(d.amount_to_collect):
		if collected_method not in METHODS:
			frappe.throw(_("Say how it was paid: cash, MoMo or not collected."))
		amount = 0 if collected_method == "Not collected" else flt(collected_amount if collected_amount not in (None, "") else d.amount_to_collect)
		if amount < 0:
			frappe.throw(_("The amount collected can't be negative."))
		d.collected_amount, d.collected_method = amount, collected_method
	d.received_by = received_by or None
	d.id_checked = cint(id_checked)
	d.photo = _attach(d, photo, "photo") or d.photo
	d.signature = _attach(d, signature, "signature") or d.signature
	d.proof_lat, d.proof_lng = flt(lat) or None, flt(lng) or None
	d.status, d.delivered_at, d.recorded_by = "Delivered", now_datetime(), None if via else frappe.session.user
	d.flags.ignore_permissions = True
	d.save()
	if via:
		d.add_comment("Info", _("Recorded as delivered by {0} with the run link.").format(via))
	if without_code:
		d.add_comment("Info", _("Recorded as delivered without the delivery code."))
	_visit(d)
	return d.status


def _check_code(d, code) -> bool:
	"""The customer's delivery code, when the delivery has one and codes are asked for. The
	courier must give it, and gets CODE_TRIES goes; staff may record without it (noted).
	Returns True when it was recorded without the code."""
	if not d.delivery_code or not ask_code():
		return False
	staff = frappe.has_permission("Rx Delivery", "write", d.name)
	given = re.sub(r"\D", "", cstr(code))
	if not given:
		if staff:
			d.code_confirmed = 0
			return True
		frappe.throw(_("Ask the customer for their delivery code."), title=_("Delivery code"))
	# wrong tries are counted in the cache: a failed request rolls the database back
	key = frappe.cache.make_key(f"rx_delivery_code_tries:{d.name}")
	tries = cint(frappe.cache.get(key))
	if not staff and tries >= CODE_TRIES:
		frappe.throw(_("Too many wrong codes for this delivery. Call the pharmacy to record it."), title=_("Delivery code"))
	if given != d.delivery_code:
		frappe.cache.incr(key)
		frappe.cache.expire(key, 24 * 3600)
		left = CODE_TRIES - tries - 1
		msg = _("That isn't the customer's delivery code.")
		if not staff:
			msg += " " + (_("{0} tries left.").format(left) if left > 0 else _("Call the pharmacy to record it."))
		frappe.throw(msg, title=_("Delivery code"))
	frappe.cache.delete(key)
	d.code_confirmed = 1
	return False


@frappe.whitelist()
def failed(name: str, reason: str, note: str | None = None, lat: float | None = None, lng: float | None = None) -> str:
	d = frappe.get_doc("Rx Delivery", name)
	_check(d)
	return record_failed(d, reason, note, lat, lng)


def record_failed(d, reason, note=None, lat=None, lng=None, via: str | None = None) -> str:
	name = d.name
	if d.status == "Failed":
		return d.status
	if d.status != "Out for delivery":
		frappe.throw(_("{0} is {1}, not out for delivery.").format(name, _(d.status)))
	if reason not in REASONS:
		frappe.throw(_("Pick a reason."))
	if reason == "Other" and not cstr(note).strip():
		frappe.throw(_("Say what happened."))
	d.failure_reason, d.failure_note = reason, cstr(note).strip() or None
	d.proof_lat, d.proof_lng = flt(lat) or None, flt(lng) or None
	d.status, d.failed_at, d.recorded_by = "Failed", now_datetime(), None if via else frappe.session.user
	d.flags.ignore_permissions = True
	d.save()
	if via:
		d.add_comment("Info", _("Recorded as not delivered by {0} with the run link.").format(via))
	_visit(d)
	return d.status


# ---- after a failed delivery (staff) ---------------------------------------------------------
@frappe.whitelist()
def try_again(name: str) -> None:
	"""Back on the dispatch board for another run; the failure stays in the timeline."""
	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("write")
	if d.status != "Failed":
		frappe.throw(_("Only a failed delivery can be tried again."))
	d.add_comment("Info", _("Not delivered on {0}: {1}{2}").format(d.trip or "-", _(d.failure_reason), f" ({d.failure_note})" if d.failure_note else ""))
	d.update(
		{
			"status": "Packed" if d.packed_at else "Pending",
			"trip": None,
			"courier": None,
			"out_at": None,
			"failure_reason": None,
			"failure_note": None,
			"failed_at": None,
			"received_by": None,
			"collected_amount": 0,
			"collected_method": None,
		}
	)
	d.save()


@frappe.whitelist()
def returned(name: str) -> str | None:
	"""Came back: Returned, and a draft return of the sale (stock back in) to check and submit."""
	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("write")
	if d.status != "Failed":
		frappe.throw(_("Only a failed delivery can be returned."))
	ret = None
	if d.source and d.source_type in ("Sales Invoice", "Delivery Note"):
		if d.source_type == "Sales Invoice":
			from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return
		else:
			from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_return
		frappe.has_permission(d.source_type, "create", throw=True)
		doc = make_sales_return(d.source)
		doc.insert()
		ret = doc.name
	d.status, d.return_doc = "Returned", ret
	d.save()
	return ret


# ---- the handover note (third parties) -------------------------------------------------------
@frappe.whitelist()
def handover(trip: str) -> dict:
	"""The run as a WhatsApp message to the courier."""
	t = frappe.get_doc("Delivery Trip", trip)
	t.check_permission("read")
	c = frappe.db.get_value("Rx Courier", {"driver": t.driver}, ["courier_name", "phone", "whatsapp"], as_dict=True) or {}
	names = [s.get("rx_delivery") for s in t.delivery_stops if s.get("rx_delivery")]
	rows = {r.name: r for r in frappe.get_all("Rx Delivery", {"name": ("in", names or [""])}, STOP_FIELDS)}
	money = lambda v, cur: frappe.format_value(v, {"fieldtype": "Currency", "options": cur})  # noqa: E731
	lines, due = [_("Run {0} · {1} stop(s)").format(t.name, len(names))], 0
	for i, s in enumerate(t.delivery_stops, 1):
		r = rows.get(s.get("rx_delivery"))
		if not r:
			continue
		where = address_text(r.address_display, r.landmark)
		lines.append("")
		lines.append(f"{i}. *{r.customer_name}* · {r.phone or ''}".rstrip(" ·"))
		for x in (where, r.landmark, r.gps_code and f"GPS {r.gps_code}"):
			if x:
				lines.append(f"   {x}")
		q = f"{r.latitude},{r.longitude}" if r.latitude and r.longitude else r.gps_code
		if q:
			lines.append(f"   https://www.google.com/maps/search/?api=1&query={q.replace(' ', '+')}")
		tags = []
		if r.payment == "Collect on delivery" and flt(r.amount_to_collect):
			tags.append(_("COLLECT {0}").format(money(r.amount_to_collect, r.currency)))
			due += flt(r.amount_to_collect)
		else:
			tags.append(_("On account") if r.payment == "On account" else _("Paid"))
		if r.controlled:
			tags.append(_("check ID, get their name"))
		if r.cold_chain:
			tags.append(_("keep cold"))
		lines.append("   " + " · ".join(tags))
		if r.notes:
			lines.append(f"   {r.notes}")
	if due:
		lines.insert(1, _("To collect in all: {0}").format(money(due, rows and next(iter(rows.values())).currency)))
	lines += ["", _("Reply with each stop: delivered (who took it, how they paid) or not delivered (why).")]
	return {"text": "\n".join(lines), "phone": wa_number(c.get("whatsapp") or c.get("phone")), "courier": c.get("courier_name")}


@frappe.whitelist()
def driver_link() -> str:
	return get_url("/rx-driver")
