# //// Neoffice — added file (no upstream equivalent). Second half of #270.
# ////
# //// set_expired_status() is a RAW SQL UPDATE. No hook, no controller, no validation runs
# //// on it — which is exactly why it could flip a SIGNED offer to 'Expired' and nothing
# //// could defend it (9bf5608ecd, seen on DEVIS-2026-00093: accepted 2026-08-18, expired
# //// 2026-09-01, the acceptance vanished from the list view of the people waiting for it).
# ////
# //// A test that only read the SQL string would prove nothing about what the database
# //// does, so this one writes real rows and reads back what the statement left. It never
# //// calls submit(): submit() commits, and this must roll back cleanly. docstatus is set
# //// on the column directly, which is all the statement looks at.
import unittest
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.roles import as_role
from frappe.utils import add_days, nowdate


class TestQuotationExpiryKeepsAccepted(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		# a real company: the `_Test Company` left by ERPNext's own suite has no fiscal year for the dates used here
		companies = frappe.get_all("Company", pluck="name", order_by="creation")
		cls.company = next((name for name in companies if not name.startswith("_Test")), None)
		cls.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		cls.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1}, "name")
		if not (cls.company and cls.customer and cls.item):
			raise unittest.SkipTest("no company / customer / item on this site")

	def tearDown(self):
		frappe.db.rollback()

	def _expired_quotation(self, status):
		"""A submitted quotation whose validity has passed, carrying `status`."""
		doc = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": self.customer,
				"company": self.company,
				"transaction_date": add_days(nowdate(), -30),
				"valid_till": add_days(nowdate(), -1),  # yesterday: the job's target
				"order_type": "Sales",
				"items": [{"item_code": self.item, "qty": 1, "rate": 100}],
			}
		)
		doc.insert(ignore_permissions=True)
		# NOT submit(): it commits, and this test must roll back. The statement under test
		# reads docstatus and status as columns, so setting them is enough.
		frappe.db.set_value("Quotation", doc.name, "docstatus", 1, update_modified=False)
		frappe.db.set_value("Quotation", doc.name, "status", status, update_modified=False)
		return doc.name

	def _status(self, name):
		return frappe.db.get_value("Quotation", name, "status")

	def test_a_signed_offer_survives_the_daily_expiry_job(self):
		"""9bf5608ecd. 'Accepted' is OUR status (the public acceptance link in
		neoffice_theme). Upstream only knows Open/Ordered, so its exclusion list did not
		hold it and the job expired an offer the customer had already signed."""
		from erpnext.selling.doctype.quotation.quotation import set_expired_status

		accepted = self._expired_quotation("Accepted")
		set_expired_status()
		self.assertEqual(
			self._status(accepted),
			"Accepted",
			"a signed offer must not be expired by the daily job",
		)

	def test_an_offer_nobody_answered_still_expires(self):
		"""The other direction: the guard must not stop the job doing its actual work.
		Without this, setting the status list to everything would pass the test above."""
		from erpnext.selling.doctype.quotation.quotation import set_expired_status

		open_quote = self._expired_quotation("Open")
		set_expired_status()
		self.assertEqual(
			self._status(open_quote),
			"Expired",
			"an offer past its validity that nobody accepted must still expire",
		)

	def test_the_two_travel_together(self):
		"""Both rows in ONE run of the job: the statement has to tell them apart, which a
		test running them separately would not prove."""
		from erpnext.selling.doctype.quotation.quotation import set_expired_status

		accepted = self._expired_quotation("Accepted")
		open_quote = self._expired_quotation("Open")
		set_expired_status()
		self.assertEqual(self._status(accepted), "Accepted")
		self.assertEqual(self._status(open_quote), "Expired")

	def test_a_lost_offer_is_left_alone(self):
		"""Upstream's own exclusions must survive our addition to the list."""
		from erpnext.selling.doctype.quotation.quotation import set_expired_status

		lost = self._expired_quotation("Lost")
		set_expired_status()
		self.assertEqual(self._status(lost), "Lost")


class TestAnExpiredQuotationNeedsThePersonsYes(unittest.TestCase):
	"""An expired quotation is not a dead end (09.12). Upstream refuses to make an order or an invoice from it
	and the only way out was a new version with a new date, which sends the customer an offer they had already
	accepted. The desk asks first and says in the call that the person went on (`accept_expired_quotation`); a caller
	that does not say it (API, bulk, an agent) is refused as before.

	Only the decision is under test (the quotation is written, never submitted: submit() commits)."""

	SETTING = "allow_sales_order_creation_for_expired_quotation"

	@classmethod
	def setUpClass(cls):
		# a real company: the `_Test Company` left by ERPNext's own suite has no fiscal year for the dates used here
		companies = frappe.get_all("Company", pluck="name", order_by="creation")
		cls.company = next((name for name in companies if not name.startswith("_Test")), None)
		cls.customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		cls.item = frappe.db.get_value("Item", {"disabled": 0, "is_sales_item": 1}, "name")
		if not (cls.company and cls.customer and cls.item):
			raise unittest.SkipTest("no company / customer / item on this site")

	def setUp(self):
		frappe.db.set_single_value("Selling Settings", self.SETTING, 0)

	def tearDown(self):
		frappe.flags.pop("args", None)  # absent, never None: the mappers read frappe.flags.get("args", {})
		frappe.flags.pop("bulk_transaction", None)  # left set by a bulk task that raised
		frappe.db.rollback()

	def _quotation(self, valid_till_in_days):
		doc = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": self.customer,
				"company": self.company,
				"transaction_date": add_days(nowdate(), -30),
				"valid_till": add_days(nowdate(), valid_till_in_days),
				"order_type": "Sales",
				"items": [{"item_code": self.item, "qty": 1, "rate": 100}],
			}
		)
		doc.insert(ignore_permissions=True)
		frappe.db.set_value("Quotation", doc.name, "docstatus", 1, update_modified=False)
		return doc.name

	def _validate(self, name, args=None):
		from erpnext.selling.doctype.quotation.quotation import validate_quotation_expiry

		return validate_quotation_expiry(name, args)

	def test_it_is_refused_without_the_persons_yes(self):
		expired = self._quotation(-1)
		with self.assertRaises(frappe.ValidationError):
			self._validate(expired)

	def test_the_yes_in_the_args_lets_it_through(self):
		expired = self._quotation(-1)
		self._validate(expired, {"accept_expired_quotation": 1})
		self._validate(expired, '{"accept_expired_quotation": 1}')

	def test_the_yes_of_make_mapped_doc_lets_it_through(self):
		"""make_mapped_doc (the desk's open_mapped_doc) hands the args of the call to the mapper in frappe.flags."""
		expired = self._quotation(-1)
		frappe.flags.args = frappe._dict({"accept_expired_quotation": 1})
		self._validate(expired)

	def test_a_no_and_a_garbled_call_are_no_yes(self):
		expired = self._quotation(-1)
		for args in ({"accept_expired_quotation": 0}, "not json", ["accept_expired_quotation"], {}):
			with self.assertRaises(frappe.ValidationError, msg=repr(args)):
				self._validate(expired, args)

	def test_a_quotation_still_valid_asks_nothing(self):
		self._validate(self._quotation(5))

	def test_the_setting_that_lets_an_expired_quotation_through_still_does(self):
		expired = self._quotation(-1)
		frappe.db.set_single_value("Selling Settings", self.SETTING, 1)
		self._validate(expired)

	def test_the_order_and_the_invoice_take_the_yes(self):
		from erpnext.selling.doctype.quotation import quotation as quotation_module

		expired = self._quotation(-1)
		yes = {"accept_expired_quotation": 1}
		with patch.object(quotation_module, "_make_sales_order", return_value="order"), patch.object(
			quotation_module, "_make_sales_invoice", return_value="invoice"
		):
			self.assertEqual(quotation_module.make_sales_order(expired, args=yes), "order")
			self.assertEqual(quotation_module.make_sales_invoice(expired, args=yes), "invoice")
			with self.assertRaises(frappe.ValidationError):
				quotation_module.make_sales_order(expired)
			with self.assertRaises(frappe.ValidationError):
				quotation_module.make_sales_invoice(expired)

	def test_a_bulk_task_is_refused_without_the_yes_and_makes_the_order_with_it(self):
		"""The list's bulk action runs `task` in a background job: it is the same decision, with the yes of its row."""
		from erpnext.selling.doctype.quotation import quotation as quotation_module
		from erpnext.utilities import bulk_transaction

		expired = self._quotation(-1)
		made = MagicMock()
		with patch.object(quotation_module, "_make_sales_order", return_value=made), as_role("sales_user"):
			with self.assertRaises(frappe.ValidationError):
				bulk_transaction.task(expired, "Quotation", "Sales Order")
			made.insert.assert_not_called()
			frappe.flags.pop("bulk_transaction", None)

			bulk_transaction.task(expired, "Quotation", "Sales Order", 1)
			made.insert.assert_called_once()

	def test_a_bulk_task_makes_the_invoice_with_the_yes_too(self):
		from erpnext.selling.doctype.quotation import quotation as quotation_module
		from erpnext.utilities import bulk_transaction

		expired = self._quotation(-1)
		made = MagicMock()
		with patch.object(quotation_module, "_make_sales_invoice", return_value=made), as_role("sales_user"):
			with self.assertRaises(frappe.ValidationError):
				bulk_transaction.task(expired, "Quotation", "Sales Invoice")
			frappe.flags.pop("bulk_transaction", None)

			bulk_transaction.task(expired, "Quotation", "Sales Invoice", 1)
			made.insert.assert_called_once()

	def test_a_quotation_still_valid_needs_no_yes_in_a_bulk_task(self):
		from erpnext.selling.doctype.quotation import quotation as quotation_module
		from erpnext.utilities import bulk_transaction

		valid = self._quotation(5)
		made = MagicMock()
		with patch.object(quotation_module, "_make_sales_order", return_value=made), as_role("sales_user"):
			bulk_transaction.task(valid, "Quotation", "Sales Order")
			made.insert.assert_called_once()

	def test_the_job_carries_the_yes_of_each_row_and_only_that_one(self):
		from erpnext.utilities import bulk_transaction

		rows = [
			{"name": "Q-YES", "accept_expired_quotation": 1},
			{"name": "Q-TEXT", "accept_expired_quotation": "1"},
			{"name": "Q-NONE"},
			{"name": "Q-ZERO", "accept_expired_quotation": 0},
			{"name": "Q-JUNK", "accept_expired_quotation": "yes"},
		]
		with patch.object(bulk_transaction, "task") as task, patch.object(
			bulk_transaction, "create_log"
		), patch.object(bulk_transaction, "show_job_status"):
			# //// Frappe 16: the job takes the args of the call too
			bulk_transaction.job(rows, "Quotation", "Sales Order", args=None)

		self.assertEqual(
			[call.args for call in task.call_args_list],
			[
				("Q-YES", "Quotation", "Sales Order", 1),
				("Q-TEXT", "Quotation", "Sales Order", 1),
				("Q-NONE", "Quotation", "Sales Order", 0),
				("Q-ZERO", "Quotation", "Sales Order", 0),
				("Q-JUNK", "Quotation", "Sales Order", 0),
			],
		)

	def test_a_retry_never_carries_a_yes(self):
		"""A quotation that failed for its date stays refused when the log is retried: nobody said yes to the retry."""
		from erpnext.utilities import bulk_transaction

		log = frappe._dict(
			name="LOG-1",
			transaction_name="Q-1",
			from_doctype="Quotation",
			to_doctype="Sales Order",
			creation="2026-12-09 10:00:00",
		)
		with patch.object(bulk_transaction, "task") as task, patch.object(
			bulk_transaction, "succeeded_since", return_value=False
		), patch.object(bulk_transaction, "update_log"):
			bulk_transaction.retry_failed_transactions([log])

		self.assertEqual([call.args for call in task.call_args_list], [("Q-1", "Quotation", "Sales Order")])
