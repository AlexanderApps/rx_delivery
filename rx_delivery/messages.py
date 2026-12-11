"""Messages to customers: the wording (Rx Delivery Settings), filled in for a delivery, sent
for now as WhatsApp links (wa.me) that staff or the courier open and send. A provider that
sends on its own (SMS, e.g. Prelude) can go in send() later, using the same wording."""

import frappe
from frappe import _
from frappe.utils import cstr, flt, fmt_money

from rx_delivery.driver import wa_number

KINDS = {"out": "msg_out", "on_way": "msg_on_way", "delivered": "msg_delivered", "failed": "msg_failed"}
DEFAULTS = {
	"out": "Hello {customer}, your order from {pharmacy} is on its way with {courier} ({courier_phone}).{amount_line}",
	"on_way": "Hello {customer}, this is {courier} from {pharmacy}. I'm on my way with your order.{amount_line}",
	"delivered": "Hello {customer}, your order from {pharmacy} has been delivered. Thank you!",
	"failed": "Hello {customer}, we couldn't deliver your order from {pharmacy} today ({reason}). Please reply to arrange another time.",
}
LABELS = {"out": "Out for delivery", "on_way": "On my way", "delivered": "Delivered", "failed": "Not delivered"}


class _Safe(dict):
	def __missing__(self, key):
		return ""


def text(kind: str, d) -> str:
	"""The message of that kind for the delivery (a doc or a dict of its fields)."""
	tpl = cstr(frappe.db.get_single_value("Rx Delivery Settings", KINDS[kind])) or DEFAULTS[kind]
	c = frappe.db.get_value("Rx Courier", d.get("courier"), ["courier_name", "phone"], as_dict=True) if d.get("courier") else None
	due = flt(d.get("amount_to_collect")) if d.get("payment") == "Collect on delivery" else 0
	amount = fmt_money(due, currency=d.get("currency")) if due else ""
	values = _Safe(
		customer=cstr(d.get("customer_name")).split(" ")[0] if d.get("customer_name") else _("there"),
		pharmacy=frappe.get_cached_value("Company", d.get("company"), "company_name") if d.get("company") else "",
		courier=c.courier_name if c else _("our courier"),
		courier_phone=(c.phone if c else "") or "",
		amount=amount,
		amount_line=(" " + _("Please have {0} ready (cash or MoMo).").format(amount)) if due else "",
		reason=_(d.get("failure_reason") or "").lower(),
		name=d.get("name") or "",
	)
	# the delivery code: only in the pharmacy's own message, never the courier's (On my way)
	code = d.get("delivery_code") if kind == "out" else None
	if code:
		from rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery import ask_code

		code = code if ask_code() else None
	values.update(
		code=code or "",
		code_line=(" " + _("Your delivery code is {0}: give it to the courier only when you have your order.").format(code)) if code else "",
	)
	try:
		out = tpl.format_map(values).strip()
	except (ValueError, IndexError):
		out = DEFAULTS[kind].format_map(values).strip()
	if code and "{code" not in tpl:
		out += values["code_line"]
	return out


def link(kind: str, d) -> dict:
	phone = wa_number(d.get("whatsapp") or d.get("phone"))
	from urllib.parse import quote

	t = text(kind, d)
	return {"kind": kind, "label": _(LABELS[kind]), "text": t, "phone": phone, "url": f"https://wa.me/{phone}?text={quote(t)}" if phone else None}


@frappe.whitelist()
def for_delivery(name: str, kind: str | None = None) -> list[dict]:
	"""The messages that fit the delivery now (or the one asked for)."""
	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("read")
	kinds = [kind] if kind else {"Out for delivery": ["out"], "Delivered": ["delivered"], "Failed": ["failed"]}.get(d.status, ["out"])
	return [link(k, d) for k in kinds if k in KINDS]


@frappe.whitelist()
def for_trip(trip: str) -> list[dict]:
	"""Out for delivery messages for each stop of a trip."""
	t = frappe.get_doc("Delivery Trip", trip)
	t.check_permission("read")
	out = []
	for s in t.delivery_stops:
		if s.get("rx_delivery"):
			d = frappe.get_doc("Rx Delivery", s.rx_delivery)
			m = link("out", d)
			m.update(delivery=d.name, customer=d.customer_name, idx=s.idx, status=d.status)
			out.append(m)
	return out


@frappe.whitelist()
def opened(name: str, kind: str) -> None:
	"""A message was opened in WhatsApp: noted in the delivery's timeline."""
	if kind not in KINDS:
		return
	d = frappe.get_doc("Rx Delivery", name)
	if not frappe.has_permission("Rx Delivery", "read", d.name):
		from rx_delivery.driver import _check

		_check(d)  # the courier it's out with
	d.add_comment("Info", _("WhatsApp message opened: {0}").format(_(LABELS[kind])))
