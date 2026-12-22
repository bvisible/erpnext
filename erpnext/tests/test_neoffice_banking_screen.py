# //// Neoffice — added file (no upstream equivalent): what our changes to the bank screen (/banking) rest on.
import json
import re
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase
from frappe.tests.roles import as_role
from frappe.utils import set_request, today

from erpnext.accounts.report.bank_reconciliation_statement.bank_reconciliation_statement import execute
from erpnext.www import banking

PAGE = Path(frappe.get_app_path("erpnext")).parent / "banking" / "index.html"


class TestNeofficeBankingScreen(IntegrationTestCase):
	def setUp(self):
		set_request(method="GET", path="/banking")

	def tearDown(self):
		frappe.form_dict.pop("embed", None)
		frappe.local.request = None

	def boot_of_the_page(self, **query):
		frappe.form_dict.update(query)
		return json.loads(json.loads(banking.get_context(frappe._dict()).boot))

	def test_a_frame_of_the_desk_receives_no_boot_of_its_own(self):
		with as_role("accountant") as accountant:
			boot = self.boot_of_the_page(embed="1")
		self.assertEqual(set(boot), {"take_desk_boot", "user", "lang"})
		self.assertEqual(boot["user"]["name"], accountant)

	def test_a_page_of_its_own_carries_the_boot_and_the_dictionary(self):
		with as_role("accountant") as accountant:
			boot = self.boot_of_the_page()
		self.assertNotIn("take_desk_boot", boot)
		self.assertEqual(boot["user"]["name"], accountant)
		self.assertIn("__messages", boot, "the page reads its French there, before anything is drawn")

	def test_the_whole_boot_is_for_the_accounts_of_the_desk(self):
		with as_role("accountant") as accountant:
			self.assertEqual(json.loads(banking.get_whole_boot())["user"]["name"], accountant)
		with as_role("portal_customer"):
			self.assertRaises(frappe.PermissionError, banking.get_whole_boot)

	def test_an_accountant_reaches_the_statements_already_imported(self):
		"""System Manager alone upstream: the import page showed an error to every accountant."""
		with as_role("accountant"):
			for right in ("read", "write", "create"):
				self.assertTrue(frappe.has_permission("Bank Statement Import Log", right), right)
		with as_role("portal_customer"):
			self.assertFalse(frappe.has_permission("Bank Statement Import Log", "read"))

	def test_the_statement_ends_on_its_four_balances_in_this_order(self):
		"""BankReconciliationStatement.tsx reads them by their place, in every language."""
		account = frappe.db.get_value("Account", {"account_type": "Bank", "is_group": 0}, ["name", "company"], as_dict=True)
		if not account:
			self.skipTest("no bank account on this site")
		frappe.local.lang = "fr"
		try:
			_columns, rows = execute(
				frappe._dict(account=account.name, company=account.company, report_date=today())
			)
			names = [frappe._(name) for name in (
				"Bank Statement balance as per General Ledger",
				"Outstanding Cheques and Deposits to clear",
				"Cheques and Deposits incorrectly cleared",
				"Calculated Bank Statement balance",
			)]
		finally:
			frappe.local.lang = "en"
		totals = [row["payment_entry"] for row in rows if row.get("payment_entry") and not row.get("payment_document")]
		self.assertEqual(totals, names)

	def test_the_page_holds_nothing_frappe_refuses_in_a_template(self):
		"""A dot followed by two underscores anywhere in the file, a comment included, answers HTTP 417 to everyone."""
		if not PAGE.exists():
			self.skipTest("the source of the screen is not on this server")
		self.assertNotRegex(PAGE.read_text(), re.escape(".") + "__")
