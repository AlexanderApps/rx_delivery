import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, now_datetime, nowdate

from rx_delivery import delivery, pos


class TestCashup(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "so_payment", "Collect on delivery")  # these orders are paid at the door
		pos.set_up()
		frappe.clear_document_cache("Rx Delivery Settings", "Rx Delivery Settings")
		self.profile = frappe.db.get_value("POS Profile", {"disabled": 0, "name": ("like", "%Teshie%")}, ["name", "company", "warehouse"], as_dict=True)
		self.company = self.profile.company
		self.cash = frappe.get_cached_value("Company", self.company, "default_cash_account")
		self.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		self.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 0, "name": ("not in", ("DELIVERY-FEE", "COURIER-PAY"))}, "name") or frappe.db.get_value(
			"Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 1}, "name"
		)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def courier(self, name, kind="Third party", **kw):
		return frappe.get_doc({"doctype": "Rx Courier", "courier_name": name, "kind": kind, "phone": "0200000000", **kw}).insert()

	def delivered(self, courier, amount, method="Cash", fee=10):
		so = frappe.get_doc(
			{"doctype": "Sales Order", "company": self.company, "customer": self.customer, "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1),
			 "items": [{"item_code": self.item, "qty": 1, "rate": amount or 10, "delivery_date": add_days(nowdate(), 1), "warehouse": self.profile.warehouse}]}
		).insert()
		so.submit()
		name = delivery.create_from("Sales Order", so.name)
		frappe.db.set_value("Rx Delivery", name, {"status": "Delivered", "courier": courier, "collected_method": method, "collected_amount": amount, "fee": fee, "delivered_at": now_datetime()})
		return name

	def cashup(self, courier, **kw):
		c = frappe.get_doc({"doctype": "Rx Courier Cash-up", "courier": courier, "company": self.company, "cash_account": self.cash, **kw})
		c.fill()
		return c

	def test_netted_pay_and_balanced_books(self):
		bolt = self.courier("_RxT Bolt", pay_basis="Per delivery", pay_rate=10, net_at_cashup=1)
		a, b = self.delivered(bolt.name, 20), self.delivered(bolt.name, 20)
		c = self.cashup(bolt.name)
		self.assertEqual((c.total_collected, c.earned, c.expected, c.handed_cash, c.shortfall), (40, 20, 20, 20, 0))
		c.insert()
		c.submit()
		self.assertTrue(c.purchase_invoice and c.journal_entry and c.supplier)
		pi = frappe.get_doc("Purchase Invoice", c.purchase_invoice)
		self.assertEqual((pi.grand_total, pi.docstatus), (20, 1))
		self.assertEqual(flt(frappe.db.get_value("Purchase Invoice", pi.name, "outstanding_amount")), 0)  # kept out of collections
		je = frappe.get_doc("Journal Entry", c.journal_entry)
		self.assertEqual(je.docstatus, 1)
		self.assertEqual(flt(je.total_debit), flt(je.total_credit))
		self.assertEqual({frappe.db.get_value("Rx Delivery", n, "cashup") for n in (a, b)}, {c.name})
		self.assertEqual(self.cashup(bolt.name).lines, [])  # nothing left to cash up
		c.cancel()
		self.assertEqual(frappe.db.get_value("Journal Entry", je.name, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Purchase Invoice", pi.name, "docstatus"), 2)
		self.assertIsNone(frappe.db.get_value("Rx Delivery", a, "cashup"))

	def test_short(self):
		rider = self.courier("_RxT Rider", kind="External rider", pay_basis="Share of fee", pay_rate=50)
		self.delivered(rider.name, 30, fee=10)
		self.delivered(rider.name, 12, method="MoMo", fee=10)
		c = self.cashup(rider.name, momo_account=self.cash)
		self.assertEqual((c.cash_collected, c.momo_collected, c.earned), (30, 12, 10))
		c.handed_cash = 25
		c.insert()
		self.assertEqual((c.expected, c.shortfall), (42, 5))  # pay not kept out: owed by Purchase Invoice
		c.submit()
		je = frappe.get_doc("Journal Entry", c.journal_entry)
		short = frappe.db.get_value("Account", {"account_name": "Courier Shortfalls", "company": self.company})
		self.assertEqual(sum(flt(r.debit) for r in je.accounts if r.account == short), 5)
		self.assertEqual(flt(frappe.db.get_value("Purchase Invoice", c.purchase_invoice, "outstanding_amount")), 10)

	def test_employee_isnt_paid_per_run(self):
		emp = frappe.db.get_value("Employee", {"company": self.company, "status": "Active"}, "name")
		if not emp:
			self.skipTest("no employee")
		staff = self.courier("_RxT Staff", kind="Employee", employee=emp, pay_basis="Per delivery", pay_rate=10, net_at_cashup=1)
		self.delivered(staff.name, 15)
		c = self.cashup(staff.name)
		self.assertEqual((c.earned, c.net_at_cashup, c.expected), (0, 0, 15))
		c.insert()
		c.submit()
		self.assertFalse(c.purchase_invoice)

	def test_pay_on_delivery_not_paid_at_the_door(self):
		s = frappe.get_single("Rx Delivery Settings")
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice", "company": self.company, "customer": self.customer, "is_pos": 1, "pos_profile": self.profile.name,
				"posting_date": nowdate(), "update_stock": 0,
				"items": [{"item_code": self.item, "qty": 1, "rate": 36}],
				"payments": [{"mode_of_payment": s.pay_on_delivery, "amount": 36}],
			}
		)
		si.set_missing_values()
		si.payments = [p for p in si.payments if p.mode_of_payment == s.pay_on_delivery] or si.payments
		for p in si.payments:
			p.amount = 36 if p.mode_of_payment == s.pay_on_delivery else 0
		si.insert()
		si.submit()
		self.assertEqual(flt(si.outstanding_amount), 0)
		rider = self.courier("_RxT Rider 2", kind="External rider")
		name = delivery.create_from("Sales Invoice", si.name)
		frappe.db.set_value("Rx Delivery", name, {"status": "Delivered", "courier": rider.name, "collected_method": "Not collected", "collected_amount": 0, "delivered_at": now_datetime()})
		c = self.cashup(rider.name)
		self.assertEqual((c.lines[0].pay_on_delivery, c.total_collected), (36, 0))
		c.insert()
		c.submit()
		self.assertEqual(flt(frappe.db.get_value("Sales Invoice", si.name, "outstanding_amount")), 36)  # now the customer owes it

	def pod_sale(self, amount=36):
		s = frappe.get_single("Rx Delivery Settings")
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice", "company": self.company, "customer": self.customer, "is_pos": 1, "pos_profile": self.profile.name,
				"posting_date": nowdate(), "update_stock": 0,
				"items": [{"item_code": self.item, "qty": 1, "rate": amount}],
			}
		)  # fmt: skip
		si.set_missing_values()
		si.payments = [p for p in si.payments if p.mode_of_payment == s.pay_on_delivery]
		for p in si.payments:
			p.amount = amount
		si.insert()
		si.submit()
		return si

	def test_pay_on_delivery_reconciliation(self):
		from rx_delivery import accounts
		from rx_delivery.rx_delivery.report.pay_on_delivery_reconciliation import pay_on_delivery_reconciliation as rec

		def run():
			_cols, data, _msg, _chart, summary = rec.execute({"company": self.company, "to_date": nowdate()})
			return {r.get("sale") or r.get("voucher_no"): r for r in data}, {s["label"]: s["value"] for s in summary}

		_rows, before = run()
		si = self.pod_sale()
		rider = self.courier("_RxT Rider 3", kind="External rider")
		name = delivery.create_from("Sales Invoice", si.name)
		frappe.db.set_value("Rx Delivery", name, {"status": "Out for delivery", "courier": rider.name})
		rows, summary = run()
		self.assertEqual((rows[si.name].open, rows[si.name].indicator), (36, "blue"))  # on the road
		self.assertEqual(summary["Open on sales"], before["Open on sales"] + 36)
		self.assertEqual(summary["Unexplained difference"], before["Unexplained difference"])  # the sale explains it

		frappe.db.set_value("Rx Delivery", name, {"status": "Delivered", "collected_method": "Cash", "collected_amount": 36, "delivered_at": now_datetime()})
		rows, _summary = run()
		self.assertEqual(rows[si.name].indicator, "orange")  # delivered: cash up the rider
		c = self.cashup(rider.name)
		c.insert()
		c.submit()
		rows, summary = run()
		self.assertNotIn(si.name, rows)  # settled
		self.assertEqual(summary["Open on sales"], before["Open on sales"])
		self.assertEqual(summary["Unexplained difference"], before["Unexplained difference"])

		# posted to the clearing account by hand: shown as another posting
		je = frappe.get_doc(
			{
				"doctype": "Journal Entry", "company": self.company, "posting_date": nowdate(),
				"accounts": [
					{"account": accounts.clearing(self.company), "debit_in_account_currency": 5},
					{"account": self.cash, "credit_in_account_currency": 5},
				],
			}
		).insert()  # fmt: skip
		je.submit()
		rows, summary = run()
		self.assertEqual((rows[je.name].open, rows[je.name].indicator), (5, "red"))
		self.assertEqual(summary["Other postings"], before["Other postings"] + 5)
