# //// Neoffice — added file (no upstream equivalent): the words of a journal entry made by a tool, on ERPNext 16.
"""Every tool that makes a journal entry (the bank, a scan, a deposit, the payroll) says what it is for in `user_remark`.
ERPNext 16 reads `remark` alone: the entry and its rows in the ledger had no words."""

import frappe
from frappe.tests.roles import as_role
from frappe.utils import nowdate

from erpnext.accounts.doctype.journal_entry.test_journal_entry import make_journal_entry
from erpnext.tests.utils import ERPNextTestSuite

WORDS = "Rent of January"
SAID = f"Note: {WORDS}"


class TestWhatAnEntryIsFor(ERPNextTestSuite):
	def entry(self, **values):
		entry = make_journal_entry("_Test Cash - _TC", "_Test Bank - _TC", 100, save=False)
		entry.update({"remark": None, "user_remark": WORDS, **values})
		with as_role("accountant"):
			entry.insert()
			entry.submit()
		return entry

	def ledger(self, entry):
		rows = frappe.get_all(
			"GL Entry",
			filters={"voucher_type": "Journal Entry", "voucher_no": entry.name},
			pluck="remarks",
		)
		self.assertEqual(len(rows), 2)
		return set(rows)

	def test_the_entry_and_its_ledger_rows_say_what_it_is_for(self):
		entry = self.entry()
		self.assertEqual(entry.remark, SAID)
		self.assertEqual(self.ledger(entry), {SAID})

	def test_the_reference_follows_the_words(self):
		entry = self.entry(cheque_no="R-1", cheque_date=nowdate())
		first, second = entry.remark.split("\n")
		self.assertEqual(first, SAID)
		self.assertIn("R-1", second)

	def test_a_remark_written_by_hand_is_kept_as_it_is(self):
		entry = self.entry(custom_remark=1, remark="My own words")
		self.assertEqual(entry.remark, "My own words")
		self.assertEqual(self.ledger(entry), {"My own words"})
