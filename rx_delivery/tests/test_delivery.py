import unittest
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_delivery import delivery, trips
from rx_delivery.rx_delivery.doctype.rx_delivery import rx_delivery as rxd


class TestDelivery(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "so_payment", "Collect on delivery")  # these orders are paid at the door
		self.company = frappe.db.get_value("Company", {}, "name")
		self.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		self.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 1}, "name")
		if frappe.get_meta("Item").has_field("rx_controlled"):
			frappe.db.set_value("Item", self.item, "rx_controlled", 0)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def order(self, qty=2, rate=10):
		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"company": self.company,
				"customer": self.customer,
				"transaction_date": nowdate(),
				"delivery_date": add_days(nowdate(), 1),
				"items": [{"item_code": self.item, "qty": qty, "rate": rate, "delivery_date": add_days(nowdate(), 1)}],
			}
		)
		so.flags.ignore_permissions = True
		so.insert()
		so.submit()
		return so

	def address(self):
		return frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": "_RxT Home",
				"address_line1": "12 Oxford St",
				"city": "Accra",
				"country": frappe.db.get_value("Company", self.company, "country") or "Ghana",
				"links": [{"link_doctype": "Customer", "link_name": self.customer}],
			}
		).insert(ignore_permissions=True).name

	def courier(self, name="_RxT Kofi", **kw):
		if frappe.db.exists("Rx Courier", name):
			return frappe.get_doc("Rx Courier", name)
		return frappe.get_doc({"doctype": "Rx Courier", "courier_name": name, "kind": "External rider", "phone": "0241234567", **kw}).insert()

	def test_sales_order_on_account(self):
		"""Tracking only (the default): nothing to collect, no zone fee."""
		frappe.db.set_single_value("Rx Delivery Settings", "so_payment", "On account")
		zone = frappe.get_doc({"doctype": "Rx Delivery Zone", "zone_name": "_RxT OA Zone", "fee": 15}).insert()
		d = frappe.get_doc({**delivery.build(self.order()), "zone": zone.name}).insert()
		self.assertEqual((d.payment, d.amount_to_collect, d.fee), ("On account", 0, 0))

	def test_from_a_sale(self):
		so = self.order()
		name = delivery.create_from("Sales Order", so.name)
		d = frappe.get_doc("Rx Delivery", name)
		self.assertEqual((d.customer, d.status, d.payment), (self.customer, "Pending", "Collect on delivery"))
		self.assertEqual(d.amount_to_collect, so.rounded_total or so.grand_total)
		self.assertIn(frappe.db.get_value("Item", self.item, "item_name"), d.items_summary)
		self.assertEqual(delivery.create_from("Sales Order", so.name), name)  # the one it has

	def test_controlled_flag(self):
		if not frappe.get_meta("Item").has_field("rx_controlled"):
			self.skipTest("no rx_controlled field")
		frappe.db.set_value("Item", self.item, "rx_controlled", 1)
		d = frappe.get_doc("Rx Delivery", delivery.create_from("Sales Order", self.order().name))
		self.assertEqual(d.controlled, 1)

	def test_courier_keeps_driver_and_vehicle(self):
		c = self.courier()
		self.assertTrue(c.driver and c.vehicle)
		self.assertEqual(c.records, "Driver page")
		self.assertEqual(frappe.db.get_value("Driver", c.driver, ["full_name", "status"]), ("_RxT Kofi", "Active"))
		c.disabled = 1
		c.save()
		self.assertEqual(frappe.db.get_value("Driver", c.driver, "status"), "Suspended")
		bolt = self.courier("_RxT Bolt", kind="Third party", company_name="Bolt")
		self.assertEqual(bolt.records, "Handover note")

	def test_trip_round(self):
		c = self.courier()
		a = self.order()
		b = self.order(qty=1)
		da = delivery.create_from("Sales Order", a.name)
		db_ = delivery.create_from("Sales Order", b.name)
		for n in (da, db_):
			frappe.db.set_value("Rx Delivery", n, "address", None)
		with self.assertRaisesRegex(frappe.ValidationError, "address"):
			trips.make_trip([da, db_], c.name)
		addr = self.address()
		for n in (da, db_):
			frappe.db.set_value("Rx Delivery", n, "address", addr)
		name = trips.make_trip([da, db_], c.name)
		trip = frappe.get_doc("Delivery Trip", name)
		self.assertEqual([s.rx_delivery for s in trip.delivery_stops], [da, db_])
		self.assertEqual(frappe.db.get_value("Rx Delivery", da, ["trip", "courier"]), (name, c.name))
		courier, failed = delivery.waiting()
		self.assertEqual((delivery.badge() or {}).get("count", 0), courier + failed)
		self.assertNotIn(da, frappe.get_all("Rx Delivery", {"trip": ("is", "not set")}, pluck="name"))

		# taken off the draft trip: back on the board
		trip.delivery_stops = [s for s in trip.delivery_stops if s.rx_delivery == da]
		trip.save()
		self.assertIsNone(frappe.db.get_value("Rx Delivery", db_, "trip"))

		# controlled: a pharmacist checks before it leaves
		frappe.db.set_value("Rx Delivery", da, "controlled", 1)
		with self.assertRaisesRegex(frappe.ValidationError, "pharmacist"):
			trip.submit()
		trip.reload()
		rxd.mark_checked(da)
		trip.submit()
		self.assertEqual(frappe.db.get_value("Rx Delivery", da, "status"), "Out for delivery")

		trip.delivery_stops[0].visited = 1
		trip.save()
		self.assertEqual(frappe.db.get_value("Rx Delivery", da, "status"), "Delivered")

	def test_cancelled_trip_puts_back(self):
		c = self.courier()
		d = delivery.create_from("Sales Order", self.order().name)
		frappe.db.set_value("Rx Delivery", d, "address", self.address())
		rxd.mark_packed(d)
		trip = frappe.get_doc("Delivery Trip", trips.make_trip([d], c.name))
		trip.submit()
		trip.cancel()
		self.assertEqual(frappe.db.get_value("Rx Delivery", d, ["status", "trip"]), ("Packed", None))
		# noted on the delivery, and the courier can be told
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": d, "content": ("like", f"%{trip.name} was cancelled%")}))
		notice = trips.cancelled_notice(trip.name)
		self.assertEqual([s.name for s in notice["stops"]], [d])
		self.assertIn(d, notice["text"])

	def test_discarded_draft_trip_puts_back(self):
		c = self.courier()
		d = delivery.create_from("Sales Order", self.order().name)
		frappe.db.set_value("Rx Delivery", d, "address", self.address())
		trip = frappe.get_doc("Delivery Trip", trips.make_trip([d], c.name))
		self.assertEqual(frappe.db.get_value("Rx Delivery", d, "trip"), trip.name)
		trip.discard()
		self.assertEqual(frappe.db.get_value("Rx Delivery", d, ["status", "trip"]), ("Pending", None))
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": d, "content": ("like", f"%{trip.name} was discarded%")}))

	def test_board_heals_a_cancelled_trip(self):
		"""A delivery a cancelled trip left behind (still linked) shows on the board at once, and
		a background job puts it back properly."""
		c = self.courier()
		d = delivery.create_from("Sales Order", self.order().name)
		frappe.db.set_value("Rx Delivery", d, "address", self.address())
		trip = frappe.get_doc("Delivery Trip", trips.make_trip([d], c.name))
		trip.submit()
		frappe.db.set_value("Delivery Trip", trip.name, "docstatus", 2)  # cancelled without our hook
		from rx_delivery import dispatch

		frappe.db.set_value("Rx Delivery", d, "status", "Packed")  # left on the dead trip, not done
		with patch("frappe.enqueue") as queued:
			self.assertIn(d, [w.name for w in dispatch.board()["waiting"]])  # shown straight away
			self.assertTrue(queued.called)  # and put back properly in the background
		self.assertEqual(trips.heal_cancelled(), [d])
		self.assertEqual(frappe.db.get_value("Rx Delivery", d, ["status", "trip"]), ("Packed", None))
		self.assertEqual(trips.heal_cancelled(), [])  # nothing left to do

	def test_only_pharmacists_check(self):
		d = delivery.create_from("Sales Order", self.order().name)
		frappe.db.set_value("Rx Delivery", d, "controlled", 1)
		user = "_rxt_disp@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Disp", "send_welcome_email": 0, "roles": [{"role": "Rx Dispatcher"}]}).insert(ignore_permissions=True)
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			rxd.mark_checked(d)

	def test_board(self):
		from rx_delivery import dispatch

		d = delivery.create_from("Sales Order", self.order().name)
		b = dispatch.board()
		self.assertIn(d, [x.name for x in b["waiting"]])
		self.assertTrue(b["pharmacist"])


class TestBadgeScope(unittest.TestCase):
	"""The Rx Home / To do tile counts only the person's branches, as the sidebar does."""

	def test_limited_person_sees_no_more_than_everyone(self):
		everyone = sum(delivery.waiting("Administrator"))
		staff = frappe.get_all("Rx Staff", {"enabled": 1, "all_branches": 0}, pluck="user", limit=5)
		for u in staff:
			self.assertLessEqual(sum(delivery.waiting(u)), everyone)
