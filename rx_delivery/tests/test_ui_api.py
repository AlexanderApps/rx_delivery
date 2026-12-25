"""rx_delivery's surface for Rx UI (rx_delivery.ui_api) stays as recorded: every name there, each
callable's parameters, and the endpoints rx_ui's pages call still whitelisted.

A failure here means a change rx_ui would feel. If it's intended: bump ui_api.CONTRACT,
update the record below to match, and raise rx_ui's compat minimum for rx_delivery.
bench --site <test-site> run-tests --module rx_delivery.tests.test_ui_api
"""

import inspect
import unittest

import frappe

from rx_delivery import ui_api

CONTRACT = 1
# name -> its signature as inspect prints it ("const" for a value)
RECORD = {
	'FAIL_REASONS': 'const',
	'OPEN': 'const',
	'create_from': '(source_type: str, source: str) -> str',
	'delivered': '(name: str, received_by: str | None = None, collected_amount: float | None = None, collected_method: str | None = None, id_checked: int = 0, photo: str | None = None, signature: str | None = None, lat: float | None = None, lng: float | None = None, code: str | None = None) -> str',
	'deliveries_badge': '(user: str | None = None) -> dict | None',
	'failed': '(name: str, reason: str, note: str | None = None, lat: float | None = None, lng: float | None = None) -> str',
	'heal_cancelled': '() -> list[str]',
	'is_pharmacist': '(user: str | None = None) -> bool',
	'make_trip': '(deliveries, courier: str, departure_time: str | None = None) -> str',
	'mark_checked': '(name: str) -> None',
	'mark_packed': '(name: str) -> None',
	'message_opened': '(name: str, kind: str) -> None',
	'messages_for': '(name: str, kind: str | None = None) -> list[dict]',
	'report_definitions': "() -> 'list[dict]'",
	'returned': '(name: str) -> str | None',
	'try_again': '(name: str) -> None',
}
# whitelisted: callable over HTTP (rx_ui's pages call some of them)
ENDPOINTS = {
	'create_from',
	'delivered',
	'failed',
	'make_trip',
	'mark_checked',
	'mark_packed',
	'message_opened',
	'messages_for',
	'returned',
	'try_again',
}


class TestUiApi(unittest.TestCase):
	def test_contract(self):
		self.assertEqual(ui_api.CONTRACT, CONTRACT, "ui_api.CONTRACT changed: update the record and rx_ui's compat")

	def test_every_name_and_signature(self):
		for name, sig in RECORD.items():
			with self.subTest(name=name):
				self.assertTrue(hasattr(ui_api, name), f"{name} is gone from ui_api")
				v = getattr(ui_api, name)
				self.assertEqual("const" if not callable(v) else str(inspect.signature(v)), sig, f"{name} changed shape")

	def test_endpoints_whitelisted(self):
		for name in ENDPOINTS:
			with self.subTest(name=name):
				self.assertIn(getattr(ui_api, name), frappe.whitelisted, f"{name} is no longer callable over HTTP")

	def test_nothing_new_unrecorded(self):
		have = {n for n in dir(ui_api) if not n.startswith("_") and n not in ("annotations", "CONTRACT") and not inspect.ismodule(getattr(ui_api, n))}
		self.assertEqual(have - set(RECORD), set(), "new names in ui_api: record them")
