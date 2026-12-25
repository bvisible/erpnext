# //// Neoffice — added file (no upstream equivalent): the letter head, the footer and the custom layout of a statement of
# //// accounts, written in the site, render with the restricted Jinja set: they read, they never write
# //// (neoffice-maintenance#3846, the last renders left out of #3807).
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from jinja2.exceptions import UndefinedError

from erpnext.accounts.doctype.process_statement_of_accounts import process_statement_of_accounts as soa

MARK = "_Test Neoffice 3846"
WRITE = "{{ frappe.new_doc('Note').update({'title': '%s'}).insert(ignore_permissions=True) }}" % MARK
REFUSED = (AttributeError, UndefinedError, frappe.ValidationError)


class TestTheStatementRendersWithTheRestrictedSet(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.delete, "Note", {"title": MARK})

	def html(self, letter_head=None, layout=None):
		doc = frappe._dict(
			letter_head=MARK if letter_head else None,
			company=MARK,
			terms_and_conditions=None,
			include_break=0,
			orientation="Portrait",
			report="General Ledger",
		)
		filters = frappe._dict(
			from_date="2026-01-01",
			to_date="2026-01-31",
			party=["C"],
			party_name=["Customer C"],
			presentation_currency="CHF",
			company=MARK,
		)
		hooks = {"process_soa_html": {"General Ledger": [layout]}} if layout else {}
		get_hooks = frappe.get_hooks
		with (
			patch.object(
				frappe,
				"get_hooks",
				side_effect=lambda hook=None, *a, **k: hooks.get(hook) or get_hooks(hook, *a, **k),
			),
			patch("frappe.www.printview.get_letter_head", return_value=frappe._dict(letter_head or {})),
		):
			return soa.get_html(doc, filters, frappe._dict(customer="C"), [], [], None)

	def assert_nothing_is_written(self, **written_in_the_site):
		with self.assertRaises(REFUSED):
			self.html(**written_in_the_site)
		self.assertEqual(frappe.db.count("Note", {"title": MARK}), 0)

	def test_a_letter_head_cannot_write(self):
		self.assert_nothing_is_written(letter_head={"content": WRITE})

	def test_a_footer_cannot_write(self):
		self.assert_nothing_is_written(letter_head={"content": "<p>Head</p>", "footer": WRITE})

	def test_a_layout_written_in_the_site_cannot_write(self):
		self.assert_nothing_is_written(layout=WRITE)

	def test_the_statement_still_renders_and_its_letter_head_still_reads(self):
		page = self.html(
			letter_head={
				"content": "<p>{{ doc.company }}|{{ frappe.db.get_value('User', 'Guest', 'name') }}</p>",
				"footer": "<p>Foot {{ doc.company }}</p>",
			}
		)
		self.assertIn(f"{MARK}|Guest", page)
		self.assertIn(f"Foot {MARK}", page)
		self.assertIn(frappe._("STATEMENT OF ACCOUNTS"), page)
