"""A courier's pay rate and a zone's fees aren't below zero, however they're saved.
bench --site <test-site> run-tests --module rx_delivery.tests.test_record_rules
"""

import unittest

import frappe


class TestRecordRules(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_courier_pay_rate(self):
		n = frappe.get_all("Rx Courier", pluck="name", limit=1)
		if not n:
			self.skipTest("no courier")
		d = frappe.get_doc("Rx Courier", n[0])
		d.pay_rate = -1
		with self.assertRaises(frappe.ValidationError):
			d.run_method("validate")

	def test_zone_fees(self):
		for f in ("fee", "fee_per_km"):
			d = frappe.new_doc("Rx Delivery Zone")
			d.set(f, -1)
			with self.subTest(f=f), self.assertRaises(frappe.ValidationError):
				d.run_method("validate")
		d = frappe.new_doc("Rx Delivery Zone")
		d.fee, d.fee_per_km = 10, 2
		d.run_method("validate")
