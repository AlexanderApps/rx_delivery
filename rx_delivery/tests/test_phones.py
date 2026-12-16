"""rx_delivery.phones (no site needed): python -m pytest rx_delivery/tests/test_phones.py"""

import unittest

from rx_delivery.phones import first, numbers, tidy, wa


class TestPhones(unittest.TestCase):
	def test_several_in_one_field(self):
		self.assertEqual(numbers("025 000 0014 / 054 000 0015", "233"), ["0250000014", "0540000015"])
		self.assertEqual(numbers("0244123456 or 020-123-4567; 0244123456", "233"), ["0244123456", "0201234567"])
		self.assertEqual(first("Tel: (024) 412 3456", "233"), "0244123456")

	def test_international_forms(self):
		self.assertEqual(tidy("+233 (0) 24 412 3456", "233"), "+233244123456")
		self.assertEqual(tidy("00233 24 412 3456", "233"), "+233244123456")
		self.assertEqual(tidy("233244123456", "233"), "+233244123456")
		self.assertEqual(tidy("+44 20 7946 0958", "233"), "+442079460958")

	def test_leading_zero_and_junk(self):
		self.assertEqual(tidy("244123456", "233"), "0244123456")
		self.assertEqual(tidy("024412345", "233"), "")  # a digit short
		self.assertEqual(tidy("call me", "233"), "")
		self.assertEqual(numbers("", "233"), [])

	def test_whatsapp_form(self):
		self.assertEqual(wa("025 000 0014 / 054 000 0015", "233"), "233250000014")
		self.assertEqual(wa("+233 24 412 3456", "233"), "233244123456")
		self.assertEqual(wa("0244123456", ""), "0244123456")  # no country code set: as typed


if __name__ == "__main__":
	unittest.main()
