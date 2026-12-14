import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_delivery import pos


class TestTill(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.company = frappe.db.get_value("Company", {}, "name")
		self.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		self.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 1}, "name")
		pos.set_up()
		frappe.clear_document_cache("Rx Delivery Settings", "Rx Delivery Settings")
		self.fee_item = frappe.db.get_single_value("Rx Delivery Settings", "fee_item")
		if not frappe.db.exists("Rx Delivery Zone", "_RxT Zone"):
			frappe.get_doc({"doctype": "Rx Delivery Zone", "zone_name": "_RxT Zone", "fee": 25, "fee_per_km": 3}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def sale(self, fee=0):
		items = [{"item_code": self.item, "qty": 1, "rate": 15, "delivery_date": add_days(nowdate(), 1)}]
		if fee:
			items.append({"item_code": self.fee_item, "qty": 1, "rate": fee, "delivery_date": add_days(nowdate(), 1)})
		so = frappe.get_doc(
			{"doctype": "Sales Order", "company": self.company, "customer": self.customer, "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1), "items": items}
		)
		so.insert()
		so.submit()
		return so

	def test_set_up(self):
		s = frappe.get_single("Rx Delivery Settings")
		self.assertTrue(s.fee_item and s.pay_on_delivery)
		self.assertEqual(frappe.db.get_value("Item", s.fee_item, "is_stock_item"), 0)
		acc = frappe.db.get_value("Mode of Payment Account", {"parent": s.pay_on_delivery, "company": self.company}, "default_account")
		self.assertEqual(frappe.db.get_value("Account", acc, "account_type"), "Cash")
		self.assertEqual(pos.set_up(), [])  # nothing left to make

	def test_details_make_the_delivery(self):
		so = self.sale(fee=21)
		info = {"phone": "0244556677", "address_text": "House 12, Boundary Road\nEast Legon", "landmark": "Blue gate", "gps_code": "GA-183-8164", "zone": "_RxT Zone", "fee": 21}
		name = pos.make(so, info, pod=36)
		d = frappe.get_doc("Rx Delivery", name)
		self.assertEqual((d.zone, d.fee, d.gps_code, d.landmark), ("_RxT Zone", 21, "GA-183-8164", "Blue gate"))
		self.assertEqual((d.payment, d.amount_to_collect), ("Collect on delivery", 36))
		self.assertNotIn(frappe.db.get_value("Item", self.fee_item, "item_name"), d.items_summary)  # the fee isn't carried
		a = frappe.get_doc("Address", d.address)
		self.assertEqual((a.address_line1, a.address_line2), ("House 12, Boundary Road", "East Legon"))
		self.assertTrue(any(l.link_name == self.customer for l in a.links))

	def test_another_customers_address_isnt_used(self):
		other = frappe.get_doc({"doctype": "Address", "address_title": "_RxT Other", "address_line1": "Elsewhere", "city": "Accra", "country": "Ghana"}).insert()
		d = frappe.get_doc("Rx Delivery", pos.make(self.sale(), {"address": other.name, "address_text": "Here", "phone": "1"}))
		self.assertNotEqual(d.address, other.name)

	def test_info_and_pay_on_delivery(self):
		so = self.sale()
		so.rx_delivery_info = json.dumps({"phone": "1"})
		self.assertEqual(pos._info(so), {"phone": "1"})
		so.rx_delivery_info = "not json"
		self.assertIsNone(pos._info(so))
		so.payments = []
		self.assertEqual(pos._pay_on_delivery(so), 0)

	def test_a_failure_never_stops_the_sale(self):
		so = self.sale()
		so.rx_delivery_info = json.dumps({"phone": "1"})
		with patch("rx_delivery.pos.make", side_effect=RuntimeError("boom")):
			pos.on_submit(so)  # no exception
		self.assertTrue(frappe.db.exists("Error Log", {"method": ("like", "%couldn't make the delivery%")}))

	def test_till_options(self):
		profile = frappe.db.get_value("POS Profile", {"disabled": 0, "company": self.company}, "name")
		o = pos.till_options(profile)
		self.assertTrue(o["enabled"])
		self.assertIn("_RxT Zone", [z.name for z in o["zones"]])
		self.assertEqual(o["fee_item"].item_code, self.fee_item)
		frappe.db.set_single_value("Rx Delivery Settings", "at_till", 0)
		frappe.clear_document_cache("Rx Delivery Settings", "Rx Delivery Settings")
		self.assertEqual(pos.till_options(profile), {"enabled": False})

	def test_till_deliveries(self):
		profile = frappe.db.get_value("POS Profile", {"disabled": 0, "company": self.company}, "name")
		if not profile:
			self.skipTest("no POS Profile")
		si = frappe.get_doc(
			{"doctype": "Sales Invoice", "company": self.company, "customer": self.customer, "pos_profile": profile, "posting_date": nowdate(),
			 "due_date": nowdate(), "update_stock": 0, "items": [{"item_code": self.item, "qty": 1, "rate": 15}]}
		).insert()  # fmt: skip
		si.submit()
		name = pos.make(si, {"phone": "0244556677", "address_text": "Here"})
		before = pos.till_deliveries(profile)
		row = next(r for r in before["rows"] if r.name == name)
		self.assertEqual((row.source, row.status), (si.name, "Pending"))
		frappe.db.set_value("Rx Delivery", name, "status", "Out for delivery")
		after = pos.till_deliveries(profile)
		self.assertEqual(after["counts"]["out"], before["counts"]["out"] + 1)
		self.assertEqual(after["counts"]["waiting"], before["counts"]["waiting"] - 1)
		self.assertNotIn(name, [r.name for r in pos.till_deliveries(profile, add_days(nowdate(), -1))["rows"]])  # another day

	def test_send_out_from_the_till(self):
		profile = frappe.db.get_value("POS Profile", {"disabled": 0, "company": self.company}, "name")
		if not profile:
			self.skipTest("no POS Profile")
		si = frappe.get_doc(
			{"doctype": "Sales Invoice", "company": self.company, "customer": self.customer, "pos_profile": profile, "posting_date": nowdate(),
			 "due_date": nowdate(), "update_stock": 0, "items": [{"item_code": self.item, "qty": 1, "rate": 15}]}
		).insert()  # fmt: skip
		si.submit()
		name = pos.make(si, {"phone": "0244556677", "address_text": "House 3, Here"})
		r = pos.till_deliveries(profile)
		self.assertIsNone(next(x for x in r["rows"] if x.name == name).blocked)
		self.assertTrue(r["dispatch"])  # Administrator may make trips
		courier = frappe.get_doc({"doctype": "Rx Courier", "courier_name": "_RxT Till Rider", "kind": "External rider", "phone": "0201112222"}).insert()
		out = pos.send_out([name], courier.name)
		self.assertEqual(frappe.db.get_value("Delivery Trip", out["trip"], "docstatus"), 1)
		self.assertEqual(frappe.db.get_value("Rx Delivery", name, ["status", "trip"]), ("Out for delivery", out["trip"]))
		with self.assertRaises(frappe.ValidationError):
			pos.send_out([name], courier.name)  # already out
