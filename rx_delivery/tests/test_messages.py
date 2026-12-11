import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_delivery import delivery, messages, trips


class TestMessages(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "so_payment", "Collect on delivery")  # these orders are paid at the door
		self.company = frappe.db.get_value("Company", {}, "name")
		self.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		self.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 1}, "name")
		self.courier = frappe.get_doc({"doctype": "Rx Courier", "courier_name": "_RxT Yaw", "kind": "External rider", "phone": "0551234567"}).insert()
		self.address = frappe.get_doc(
			{"doctype": "Address", "address_title": "_RxT", "address_line1": "1 Road", "city": "Accra", "country": "Ghana", "links": [{"link_doctype": "Customer", "link_name": self.customer}]}
		).insert().name

	def tearDown(self):
		frappe.db.rollback()

	def out(self):
		so = frappe.get_doc(
			{"doctype": "Sales Order", "company": self.company, "customer": self.customer, "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1),
			 "items": [{"item_code": self.item, "qty": 1, "rate": 50, "delivery_date": add_days(nowdate(), 1)}]}
		).insert()
		so.submit()
		name = delivery.create_from("Sales Order", so.name)
		frappe.db.set_value("Rx Delivery", name, {"address": self.address, "phone": "0244556677"})
		trip = frappe.get_doc("Delivery Trip", trips.make_trip([name], self.courier.name))
		trip.submit()
		return trip, name

	def test_out_for_delivery(self):
		trip, name = self.out()
		(m,) = messages.for_delivery(name)
		self.assertEqual(m["kind"], "out")
		self.assertIn("_RxT Yaw", m["text"])
		self.assertIn("0551234567", m["text"])
		self.assertIn("ready", m["text"])  # money to have ready
		self.assertEqual(m["phone"], "233244556677")
		self.assertTrue(m["url"].startswith("https://wa.me/233244556677?text="))
		rows = messages.for_trip(trip.name)
		self.assertEqual([r["delivery"] for r in rows], [name])
		messages.opened(name, "out")
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": name, "content": ("like", "%Out for delivery%")}))

	def test_own_wording_and_a_bad_blank(self):
		_trip, name = self.out()
		frappe.db.set_single_value("Rx Delivery Settings", "msg_out", "Hi {customer}, {courier} is coming. {nonsense}")
		self.assertTrue(messages.text("out", frappe.get_doc("Rx Delivery", name)).endswith("is coming."))
		frappe.db.set_single_value("Rx Delivery Settings", "msg_out", "Broken {customer")
		self.assertIn("on its way", messages.text("out", frappe.get_doc("Rx Delivery", name)))  # falls back

	def test_reports(self):
		from rx_delivery.rx_delivery.report.courier_performance import courier_performance
		from rx_delivery.rx_delivery.report.deliveries import deliveries

		_trip, name = self.out()
		cols, data, _m, chart, summary = deliveries.execute({"from_date": add_days(nowdate(), -1), "to_date": nowdate()})
		self.assertIn(name, [r.name for r in data])
		self.assertEqual(chart["data"]["labels"][2], "Out for delivery")
		frappe.db.set_value("Rx Delivery", name, {"status": "Delivered", "delivered_at": frappe.utils.now_datetime(), "collected_method": "Cash", "collected_amount": 50})
		cols, data = courier_performance.execute({"from_date": add_days(nowdate(), -1), "to_date": nowdate(), "courier": self.courier.name})
		self.assertEqual((data[0]["delivered"], data[0]["collected"], data[0]["held"], data[0]["rate"]), (1, 50, 50, 100))
