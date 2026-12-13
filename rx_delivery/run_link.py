"""Run links: a courier without an account (a Bolt rider, a stand-in) records their run on the
driver page from a private link the pharmacy sends them by WhatsApp (wa.me, from the
dispatcher's own WhatsApp). The driver page with a login stays as it is.

The link is /rx-driver#run=<key>: the key is after the #, so the browser never sends it to the
server with the page (it's not in web logs, and WhatsApp's link preview opens a plain page);
the page sends it with each request. Only a hash of the key is kept, on the Delivery Trip.

A link:
- is for one submitted trip: its stops, and recording them (Delivered / Not delivered, the
  same checks as the driver page: delivery code, payment, ID for controlled drugs);
- works until Rx Delivery Settings' "Run Link Works For" hours from sending, and stops when a
  new one is sent, when it's stopped from the trip, or when the trip is cancelled;
- with "One Phone per Run Link" (on unless unticked), works only on the first phone that opens
  it (a forwarded link shows "open on another phone").
Each delivery recorded with it says so in its timeline."""

import hashlib
import re
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_to_date, cint, cstr, format_datetime, get_datetime, get_url, now_datetime

from rx_delivery import driver

FIELDS = ("rx_link_hash", "rx_link_device", "rx_link_expires")
GONE = "This link doesn't work any more. Ask the pharmacy to send you a new one."


def ensure_fields() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	common = {"allow_on_submit": 1, "no_copy": 1, "read_only": 1, "print_hide": 1, "report_hide": 1}
	create_custom_fields(
		{
			"Delivery Trip": [
				{"fieldname": "rx_link_hash", "fieldtype": "Data", "label": "Run Link Key", "hidden": 1, "insert_after": "departure_time", **common},
				{"fieldname": "rx_link_device", "fieldtype": "Data", "label": "Run Link Phone", "hidden": 1, "insert_after": "rx_link_hash", **common},
				{
					"fieldname": "rx_link_expires",
					"fieldtype": "Datetime",
					"label": "Run Link Works Until",
					"insert_after": "rx_link_device",
					"depends_on": "eval:doc.rx_link_hash",
					**common,
				},
			]
		},
		update=True,
	)


def _hash(value: str) -> str:
	return hashlib.sha256(cstr(value).encode()).hexdigest()


def _hours() -> int:
	v = frappe.db.get_single_value("Rx Delivery Settings", "run_link_hours")
	return cint(v) if cint(v) > 0 else 24


def _one_phone() -> bool:
	v = frappe.db.get_single_value("Rx Delivery Settings", "run_link_one_phone")
	return True if v is None else bool(cint(v))


def _courier(trip):
	return frappe.db.get_value("Rx Courier", {"driver": trip.driver}, ["name", "courier_name", "phone", "whatsapp"], as_dict=True) if trip.driver else None


# ---- the pharmacy: send and stop ----------------------------------------------------------------
@frappe.whitelist(methods=["POST"])
def make(trip: str) -> dict:
	"""A new run link for the trip (the one before stops working), and the WhatsApp message."""
	t = frappe.get_doc("Delivery Trip", trip)
	t.check_permission("read")
	frappe.has_permission("Rx Delivery", "write", throw=True)  # the link records deliveries
	if t.docstatus != 1 or t.status in ("Completed", "Cancelled"):
		frappe.throw(_("A run link is for a submitted trip that isn't finished."))
	c = _courier(t)
	if not c:
		frappe.throw(_("The trip's driver isn't a courier (Rx Courier)."))
	key = secrets.token_urlsafe(24)
	expires = add_to_date(now_datetime(), hours=_hours())
	frappe.db.set_value("Delivery Trip", t.name, {"rx_link_hash": _hash(key), "rx_link_device": None, "rx_link_expires": expires})
	t.add_comment("Info", _("Run link made for {0} (works until {1}).").format(c.courier_name, format_datetime(expires)))
	url = get_url(f"/rx-driver#run={key}")
	stops = len([s for s in t.delivery_stops if s.get("rx_delivery")])
	company = frappe.get_cached_value("Company", t.company, "company_name")
	text = "\n".join(
		[
			_("Hello {0}, here is your run from {1}: {2} stop(s).").format(c.courier_name, company, stops),
			_("Open the link to see your stops and record each delivery:"),
			url,
			_("It works until {0}, on this phone only. Don't share it.").format(format_datetime(expires))
			if _one_phone()
			else _("It works until {0}. Don't share it.").format(format_datetime(expires)),
		]
	)
	return {"url": url, "text": text, "phone": driver.wa_number(c.whatsapp or c.phone), "courier": c.courier_name, "expires": expires}


@frappe.whitelist(methods=["POST"])
def stop(trip: str) -> None:
	t = frappe.get_doc("Delivery Trip", trip)
	t.check_permission("read")
	frappe.has_permission("Rx Delivery", "write", throw=True)
	if not t.get("rx_link_hash"):
		return
	frappe.db.set_value("Delivery Trip", t.name, {"rx_link_hash": None, "rx_link_device": None, "rx_link_expires": None})
	t.add_comment("Info", _("Run link stopped."))


# ---- the courier: the link's trip ---------------------------------------------------------------
def _trip(k, device) -> frappe._dict:
	"""The trip the key opens, or an error the page shows. The phone is checked (and the first
	one kept) when One Phone per Run Link is on."""
	k = cstr(k).strip()
	if not re.fullmatch(r"[\w-]{20,64}", k):
		frappe.throw(_(GONE), frappe.PermissionError)
	t = frappe.db.get_value(
		"Delivery Trip", {"rx_link_hash": _hash(k)}, ["name", "docstatus", "status", "driver", "company", "departure_time", "rx_link_device", "rx_link_expires"], as_dict=True
	)
	if not t:
		frappe.throw(_(GONE), frappe.PermissionError)
	if t.docstatus == 2:
		frappe.throw(_("Run {0} was cancelled: don't deliver it. Bring the packages back to the pharmacy.").format(t.name), frappe.PermissionError)
	if not t.rx_link_expires or get_datetime(t.rx_link_expires) < now_datetime():
		frappe.throw(_("This link has expired. Ask the pharmacy to send you a new one."), frappe.PermissionError)
	if _one_phone():
		device = cstr(device).strip()
		if not re.fullmatch(r"[\w-]{16,64}", device):
			frappe.throw(_("This phone can't keep the link (its browser storage is off)."), frappe.PermissionError)
		mine = _hash(device)
		if not t.rx_link_device:
			# the first phone keeps it (two opening at once: only one gets it)
			frappe.db.sql(
				"update `tabDelivery Trip` set rx_link_device=%s where name=%s and coalesce(rx_link_device, '')=''", (mine, t.name)
			)
			t.rx_link_device = frappe.db.get_value("Delivery Trip", t.name, "rx_link_device")
		if t.rx_link_device != mine:
			frappe.throw(_("This link is open on another phone. Ask the pharmacy to send you a new one."), frappe.PermissionError)
	c = _courier(t)
	if not c:
		frappe.throw(_(GONE), frappe.PermissionError)
	t.courier = c
	return t


def _delivery(t, name):
	d = frappe.get_doc("Rx Delivery", cstr(name))
	if d.trip != t.name:
		frappe.throw(_("This delivery isn't on your run."), frappe.PermissionError)
	return d


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=240, seconds=600)
def run(k: str, device: str | None = None) -> dict:
	"""The driver page's list for the link's trip (the same shape as driver.my_runs)."""
	t = _trip(k, device)
	trip = frappe._dict(name=t.name, departure_time=t.departure_time, status=t.status, company=t.company)
	driver.trip_stops(trip, t.courier.name)
	return {
		"courier": t.courier.courier_name,
		"trips": [trip],
		"reasons": driver.REASONS,
		"methods": driver.METHODS,
		"until": format_datetime(t.rx_link_expires),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=600)
def delivered(
	k: str,
	name: str,
	device: str | None = None,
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
	t = _trip(k, device)
	d = _delivery(t, name)
	return driver.record_delivered(
		d, received_by, collected_amount, collected_method, id_checked, photo, signature, lat, lng, code, via=t.courier.courier_name
	)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=600)
def failed(k: str, name: str, reason: str, device: str | None = None, note: str | None = None, lat: float | None = None, lng: float | None = None) -> str:
	t = _trip(k, device)
	d = _delivery(t, name)
	return driver.record_failed(d, reason, note, lat, lng, via=t.courier.courier_name)
