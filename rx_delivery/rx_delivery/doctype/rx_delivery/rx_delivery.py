"""One order to deliver. Its status follows the run: Pending → Packed → Out for delivery →
Delivered, or Failed → Returned (rx_delivery.trips keeps it in step with the Delivery Trip)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, now_datetime

OPEN = ("Pending", "Packed")


def ask_code() -> bool:
	"""Rx Delivery Settings' "Ask for a Delivery Code" (off unless ticked)."""
	return bool(cint(frappe.db.get_single_value("Rx Delivery Settings", "ask_code")))


def new_code() -> str:
	import secrets

	return f"{secrets.randbelow(10000):04d}"


class RxDelivery(Document):
	def validate(self):
		self.tidy_phones()
		if not self.whatsapp:
			self.whatsapp = self.phone
		if self.address and (self.is_new() or self.has_value_changed("address") or not self.address_display):
			from frappe.contacts.doctype.address.address import get_address_display

			# the Address as a dict: whoever saves (a courier on the driver page) needn't read Addresses
			self.address_display = get_address_display(frappe.get_doc("Address", self.address).as_dict())
		elif not self.address:
			self.address_display = None
		if self.payment in ("Prepaid", "On account"):
			self.amount_to_collect = 0
		elif not flt(self.amount_to_collect):
			self.amount_to_collect = flt(self.grand_total)
		# a Sales Order's delivery is tracked, not charged: no zone fee suggested
		if self.zone and self.is_new() and not flt(self.fee) and self.source_type not in ("Sales Order", "Stock Entry"):
			self.fee = flt(frappe.db.get_value("Rx Delivery Zone", self.zone, "fee"))
		self.fee = flt(self.fee)  # 0, not empty, when there's none
		if not self.currency:
			self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		# not once it's left: the customer was never told a code the courier would then need
		if not self.delivery_code and self.status in OPEN and ask_code():
			self.delivery_code = new_code()

	def tidy_phones(self):
		"""One number per field (rx_delivery.phones): "025 000 0014 / 054 000 0015" → phone
		0250000014, WhatsApp 0540000015 (the second number, when WhatsApp is empty)."""
		from rx_delivery import phones

		cc = frappe.db.get_single_value("Rx Delivery Settings", "country_code")
		found = phones.numbers(self.phone, cc)
		if self.whatsapp:
			self.whatsapp = phones.first(self.whatsapp, cc) or (found[1] if len(found) > 1 else None)
		elif len(found) > 1:
			self.whatsapp = found[1]
		self.phone = found[0] if found else None

	def on_trash(self):
		if self.trip and frappe.db.get_value("Delivery Trip", self.trip, "docstatus") == 1:
			frappe.throw(_("{0} is on Delivery Trip {1}: cancel the trip first.").format(self.name, self.trip))


@frappe.whitelist()
def mark_packed(name: str) -> None:
	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("write")
	if d.status != "Pending":
		frappe.throw(_("Only a pending delivery can be marked packed."))
	d.status, d.packed_at = "Packed", now_datetime()
	d.save()


@frappe.whitelist()
def mark_checked(name: str) -> None:
	"""A pharmacist checked a controlled-drug order and signs for it."""
	from rx_delivery.delivery import is_pharmacist

	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("write")
	if not is_pharmacist():
		frappe.throw(_("Only a pharmacist can check a controlled-drug delivery."), frappe.PermissionError)
	if d.status not in OPEN:
		frappe.throw(_("This delivery has already left."))
	d.checked_by, d.checked_at = frappe.session.user, now_datetime()
	d.save()


@frappe.whitelist()
def cancel(name: str) -> None:
	d = frappe.get_doc("Rx Delivery", name)
	d.check_permission("write")
	if d.status not in OPEN:
		frappe.throw(_("Only a delivery that hasn't left can be cancelled."))
	if d.trip:
		frappe.throw(_("Take it off Delivery Trip {0} first.").format(d.trip))
	d.status = "Cancelled"
	d.save()
