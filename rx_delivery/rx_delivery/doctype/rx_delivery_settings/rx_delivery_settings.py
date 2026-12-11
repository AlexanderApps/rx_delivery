from frappe.model.document import Document


class RxDeliverySettings(Document):
	def on_update(self):
		# codes switched on: the deliveries that haven't left get theirs now (one already out
		# keeps none: its customer wasn't told one)
		if self.ask_code and self.has_value_changed("ask_code"):
			import frappe

			from rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery import OPEN, new_code

			for name in frappe.get_all("Rx Delivery", {"status": ("in", OPEN), "delivery_code": ("is", "not set")}, pluck="name"):
				frappe.db.set_value("Rx Delivery", name, "delivery_code", new_code(), update_modified=False)
