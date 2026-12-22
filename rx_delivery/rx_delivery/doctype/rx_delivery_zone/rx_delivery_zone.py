import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class RxDeliveryZone(Document):
	def validate(self):
		if flt(self.fee) < 0 or flt(self.fee_per_km) < 0:
			frappe.throw(_("Fees can't be below zero."))
