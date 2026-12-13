import base64

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_delivery import delivery, driver, trips

PNG = "data:image/png;base64," + base64.b64encode(
	bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6360000002000154a24f5b0000000049454e44ae426082")
).decode()


class TestDriver(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "so_payment", "Collect on delivery")  # these orders are paid at the door
		self.company = frappe.db.get_value("Company", {}, "name")
		self.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		self.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0, "is_stock_item": 1}, "name")
		self.user = self.make_user("_rxt_rider@example.com")
		self.courier = frappe.get_doc(
			{"doctype": "Rx Courier", "courier_name": "_RxT Rider", "kind": "External rider", "phone": "0241112222", "user": self.user}
		).insert()
		self.address = frappe.get_doc(
			{"doctype": "Address", "address_title": "_RxT", "address_line1": "1 Road", "city": "Accra", "country": "Ghana", "links": [{"link_doctype": "Customer", "link_name": self.customer}]}
		).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_user(self, email):
		if not frappe.db.exists("User", email):
			frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0, "user_type": "Website User"}).insert(ignore_permissions=True)
		return email

	def out(self, n=1, controlled=0):
		"""n deliveries on a submitted trip with the test courier."""
		names = []
		for _ in range(n):
			so = frappe.get_doc(
				{"doctype": "Sales Order", "company": self.company, "customer": self.customer, "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1),
				 "items": [{"item_code": self.item, "qty": 1, "rate": 20, "delivery_date": add_days(nowdate(), 1)}]}
			).insert()
			so.submit()
			name = delivery.create_from("Sales Order", so.name)
			frappe.db.set_value("Rx Delivery", name, {"address": self.address, "controlled": controlled, "checked_by": "Administrator" if controlled else None})
			names.append(name)
		trip = frappe.get_doc("Delivery Trip", trips.make_trip(names, self.courier.name))
		trip.submit()
		return trip, names

	def test_courier_gets_the_role_and_their_runs(self):
		self.assertIn(driver.COURIER_ROLE, frappe.get_roles(self.user))
		trip, names = self.out(2)
		frappe.set_user(self.user)
		runs = driver.my_runs()
		self.assertEqual([t.name for t in runs["trips"]], [trip.name])
		self.assertEqual([s.name for s in runs["trips"][0].stops], names)
		self.assertTrue(runs["trips"][0].stops[0].wa.startswith("233"))

	def test_delivered_with_proof(self):
		trip, (name,) = self.out()
		frappe.set_user(self.user)
		with self.assertRaisesRegex(frappe.ValidationError, "how it was paid"):
			driver.delivered(name, received_by="Ama")
		driver.delivered(name, received_by="Ama", collected_method="MoMo", collected_amount=20, photo=PNG, signature=PNG)
		frappe.set_user("Administrator")
		d = frappe.get_doc("Rx Delivery", name)
		self.assertEqual((d.status, d.received_by, d.collected_method, d.collected_amount, d.recorded_by), ("Delivered", "Ama", "MoMo", 20, self.user))
		self.assertTrue(d.photo and d.signature)
		self.assertTrue(frappe.db.get_value("File", {"file_url": d.photo}, "is_private"))
		trip.reload()
		self.assertEqual((trip.delivery_stops[0].visited, trip.status), (1, "Completed"))
		frappe.set_user(self.user)
		self.assertEqual(driver.delivered(name), "Delivered")  # sent again from the phone: fine

	def test_controlled_needs_id_and_name(self):
		_trip, (name,) = self.out(controlled=1)
		frappe.set_user(self.user)
		with self.assertRaisesRegex(frappe.ValidationError, "ID"):
			driver.delivered(name, received_by="Ama", collected_method="Cash")
		driver.delivered(name, received_by="Ama", id_checked=1, collected_method="Cash")

	def test_delivery_code(self):
		frappe.db.set_single_value("Rx Delivery Settings", "ask_code", 1)
		_trip, (name, other) = self.out(2)
		d = frappe.get_doc("Rx Delivery", name)
		self.assertRegex(d.delivery_code, r"^\d{4}$")
		from rx_delivery import messages

		self.assertIn(d.delivery_code, messages.text("out", d))  # the pharmacy's message has it
		self.assertNotIn(d.delivery_code, messages.text("on_way", d))  # the courier's doesn't
		frappe.cache.delete(frappe.cache.make_key(f"rx_delivery_code_tries:{name}"))
		frappe.set_user(self.user)
		stop = driver.my_runs()["trips"][0].stops[0]
		self.assertTrue(stop.needs_code)
		self.assertNotIn("delivery_code", stop)
		with self.assertRaisesRegex(frappe.ValidationError, "delivery code"):
			driver.delivered(name, collected_method="Cash")
		wrong = "0000" if d.delivery_code != "0000" else "1111"
		with self.assertRaisesRegex(frappe.ValidationError, "tries left"):
			driver.delivered(name, collected_method="Cash", code=wrong)
		driver.delivered(name, collected_method="Cash", code=d.delivery_code)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Rx Delivery", name, ["status", "code_confirmed"]), ("Delivered", 1))
		driver.delivered(other, collected_method="Cash")  # staff: without the code, noted
		self.assertEqual(frappe.db.get_value("Rx Delivery", other, "code_confirmed"), 0)
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": other, "content": ("like", "%without the delivery code%")}))

	def test_items_on_the_driver_page(self):
		_trip, (shown, hidden) = self.out(2)
		frappe.db.set_single_value("Rx Delivery Settings", "driver_items", 0)
		frappe.db.set_value("Rx Delivery", shown, "driver_items", "Show")
		frappe.set_user(self.user)
		stops = {s.name: s for s in driver.my_runs()["trips"][0].stops}
		self.assertTrue(stops[shown].items_summary)
		self.assertIsNone(stops[hidden].items_summary)
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "driver_items", 1)
		frappe.db.set_value("Rx Delivery", hidden, "driver_items", "Hide")
		frappe.set_user(self.user)
		stops = {s.name: s for s in driver.my_runs()["trips"][0].stops}
		self.assertTrue(stops[shown].items_summary)
		self.assertIsNone(stops[hidden].items_summary)

	def test_no_code_unless_asked(self):
		frappe.db.set_single_value("Rx Delivery Settings", "ask_code", 0)
		_trip, (name,) = self.out()
		self.assertFalse(frappe.db.get_value("Rx Delivery", name, "delivery_code"))

	def test_not_their_run(self):
		_trip, (name,) = self.out()
		frappe.set_user(self.make_user("_rxt_other@example.com"))
		with self.assertRaises(frappe.PermissionError):
			driver.delivered(name, collected_method="Cash")

	def test_failed_then_try_again(self):
		trip, (name,) = self.out()
		frappe.set_user(self.user)
		with self.assertRaisesRegex(frappe.ValidationError, "what happened"):
			driver.failed(name, "Other")
		driver.failed(name, "Not home", "No answer at the gate")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Rx Delivery", name, "status"), "Failed")
		trip.reload()
		self.assertEqual(trip.delivery_stops[0].visited, 1)
		driver.try_again(name)
		d = frappe.get_doc("Rx Delivery", name)
		self.assertEqual((d.status, d.trip, d.failure_reason), ("Pending", None, None))
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": name, "content": ("like", "%Not home%")}))

	def test_returned_sales_order(self):
		_trip, (name,) = self.out()
		driver.failed(name, "Refused")
		self.assertIsNone(driver.returned(name))  # a Sales Order moved no stock
		self.assertEqual(frappe.db.get_value("Rx Delivery", name, "status"), "Returned")

	def test_handover(self):
		trip, _names = self.out(2)
		h = driver.handover(trip.name)
		self.assertIn(frappe.db.get_value("Customer", self.customer, "customer_name"), h["text"])
		self.assertIn("COLLECT", h["text"])
		self.assertEqual(h["phone"], "233241112222")

	def test_home_page_only_for_couriers(self):
		self.assertEqual(driver.home_page(self.user), "rx-driver")  # a website user with Rx Courier
		self.assertIsNone(driver.home_page("Administrator"))  # holds every role, but uses the desk
		staff = "_rxt_staff@example.com"
		if not frappe.db.exists("User", staff):
			frappe.get_doc({"doctype": "User", "email": staff, "first_name": "Staff", "send_welcome_email": 0, "user_type": "System User", "roles": [{"role": "Rx Courier"}, {"role": "Sales User"}]}).insert(ignore_permissions=True)
		self.assertIsNone(driver.home_page(staff))  # a desk user who also delivers keeps the desk
		self.assertIsNone(driver.home_page(self.make_user("_rxt_portal@example.com")))  # no Rx Courier



class TestRunLink(IntegrationTestCase):
	"""A courier without an account records the run from the trip's run link."""

	setUp, tearDown, make_user, out = TestDriver.setUp, TestDriver.tearDown, TestDriver.make_user, TestDriver.out
	PHONE = "a1b2c3d4e5f60718293a4b5c"

	def link(self, trip):
		from rx_delivery import run_link

		frappe.set_user("Administrator")
		m = run_link.make(trip.name)
		return m, m["url"].split("#run=")[1]

	def test_run_link_records_the_run(self):
		from rx_delivery import run_link

		trip, (first, second) = self.out(2)
		m, key = self.link(trip)
		self.assertIn(m["url"], m["text"])
		self.assertTrue(m["phone"].startswith("233"))
		self.assertNotEqual(frappe.db.get_value("Delivery Trip", trip.name, "rx_link_hash"), key)  # only a hash is kept
		frappe.set_user("Guest")
		r = run_link.run(key, device=self.PHONE)
		self.assertEqual([s.name for s in r["trips"][0].stops], [first, second])
		self.assertEqual(r["courier"], "_RxT Rider")
		run_link.delivered(key, first, device=self.PHONE, received_by="Ama", collected_method="Cash")
		run_link.failed(key, second, device=self.PHONE, reason="Not home")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Rx Delivery", first, ["status", "recorded_by"]), ("Delivered", None))
		self.assertEqual(frappe.db.get_value("Rx Delivery", second, "status"), "Failed")
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": first, "content": ("like", "%with the run link%")}))

	def test_one_phone_and_only_its_trip(self):
		from rx_delivery import run_link

		trip, (name,) = self.out()
		_other_trip, (other,) = self.out()
		_m, key = self.link(trip)
		frappe.set_user("Guest")
		run_link.run(key, device=self.PHONE)
		with self.assertRaisesRegex(frappe.PermissionError, "another phone"):
			run_link.run(key, device="ffffffffffffffffffffffff")
		with self.assertRaisesRegex(frappe.PermissionError, "isn't on your run"):
			run_link.delivered(key, other, device=self.PHONE, collected_method="Cash")
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Delivery Settings", "run_link_one_phone", 0)
		frappe.set_user("Guest")
		run_link.run(key, device="ffffffffffffffffffffffff")  # forwarding allowed when switched off

	def test_new_link_expired_cancelled(self):
		from rx_delivery import run_link

		trip, _names = self.out()
		_m, old = self.link(trip)
		_m, key = self.link(trip)
		frappe.set_user("Guest")
		with self.assertRaisesRegex(frappe.PermissionError, "doesn't work any more"):
			run_link.run(old, device=self.PHONE)
		with self.assertRaisesRegex(frappe.PermissionError, "doesn't work any more"):
			run_link.run("not-a-real-key-at-all-xxxxx", device=self.PHONE)
		run_link.run(key, device=self.PHONE)
		frappe.set_user("Administrator")
		frappe.db.set_value("Delivery Trip", trip.name, "rx_link_expires", add_days(nowdate(), -1))
		frappe.set_user("Guest")
		with self.assertRaisesRegex(frappe.PermissionError, "expired"):
			run_link.run(key, device=self.PHONE)
		frappe.set_user("Administrator")
		_m, key = self.link(trip)
		run_link.stop(trip.name)
		frappe.set_user("Guest")
		with self.assertRaisesRegex(frappe.PermissionError, "doesn't work any more"):
			run_link.run(key, device=self.PHONE)
		frappe.set_user("Administrator")
		_m, key = self.link(trip)
		frappe.db.set_value("Delivery Trip", trip.name, "docstatus", 2)
		frappe.set_user("Guest")
		with self.assertRaisesRegex(frappe.PermissionError, "cancelled"):
			run_link.run(key, device=self.PHONE)

	def test_staff_only_send_links(self):
		from rx_delivery import run_link

		trip, _names = self.out()
		frappe.set_user(self.user)  # the courier: can't make links
		with self.assertRaises(frappe.PermissionError):
			run_link.make(trip.name)
