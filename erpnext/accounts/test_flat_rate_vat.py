# //// Neoffice — added file (no upstream equivalent)
"""The flat rate of a company is read where our settings are, and asked of nothing where they are not."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.accounts.flat_rate_vat import SETTINGS, settles_vat_at_the_flat_rate


class TestTheFlatRateOfACompany(FrappeTestCase):
	def test_a_site_without_our_settings_has_no_flat_rate(self):
		with (
			patch.object(frappe.db, "table_exists", return_value=False) as asked,
			patch.object(frappe.db, "get_value", side_effect=AssertionError("read all the same")),
		):
			self.assertFalse(settles_vat_at_the_flat_rate("A company"))
		asked.assert_called_once_with(SETTINGS)

	def test_a_company_at_the_flat_rate_and_one_that_is_not(self):
		for method, answer in (("Flat-rate taxation", True), ("Effective method", False), (None, False)):
			with (
				self.subTest(method=method),
				patch.object(frappe.db, "table_exists", return_value=True),
				patch.object(frappe.db, "get_value", return_value=method),
			):
				self.assertEqual(settles_vat_at_the_flat_rate("A company"), answer)
