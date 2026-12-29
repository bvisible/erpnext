# //// Neoffice — added file (no upstream equivalent): a customer used by the system (the walk-in customer of the till, flagged by
# //// the Neoffice theme) is offered no loyalty programme, whoever asks. The rule was in Customer.set_loyalty_program alone: a sales
# //// invoice made by hand asked get_loyalty_programs, which wrote the only programme on the customer (29.12.2026).
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from erpnext.accounts.doctype.sales_invoice import sales_invoice
from erpnext.selling.doctype.customer import customer as customer_module

PROGRAMME = "Zz Programme For Everybody"


class TestNeofficeTheWalkInCustomerHasNoLoyaltyProgramme(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)  # each test makes the same programme and customers
		frappe.get_doc(
			{
				"doctype": "Loyalty Program",
				"loyalty_program_name": PROGRAMME,
				"auto_opt_in": 1,
				"from_date": add_days(today(), -1),
				"collection_rules": [{"tier_name": "One", "collection_factor": 10, "min_spent": 0}],
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)

	def _customer(self, name, **values):
		doc = frappe.new_doc("Customer")
		doc.update({"customer_name": name, "customer_type": "Individual"})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)
		doc.db_set("loyalty_program", None)
		# the flag is a field of the Neoffice theme: said on the document, so that the test runs without it
		doc.update(values)
		return doc

	def test_a_customer_used_by_the_system_is_offered_no_programme(self):
		self.assertIn(PROGRAMME, customer_module.get_loyalty_programs(self._customer("Zz Anna")))
		self.assertEqual(
			customer_module.get_loyalty_programs(self._customer("Zz Walk-in", used_by_system=1)), []
		)

	def test_chosen_on_an_invoice_it_is_not_enrolled(self):
		walk_in = self._customer("Zz Walk-in", used_by_system=1)
		real = frappe.get_doc
		with patch.object(
			sales_invoice.frappe,
			"get_doc",
			lambda *args, **kwargs: walk_in if args == ("Customer", walk_in.name) else real(*args, **kwargs),
		):
			self.assertEqual(sales_invoice.get_loyalty_programs(walk_in.name), [])
		self.assertFalse(frappe.db.get_value("Customer", walk_in.name, "loyalty_program"))

	def test_saved_it_is_not_enrolled_either(self):
		walk_in = self._customer("Zz Walk-in", used_by_system=1)
		walk_in.set_loyalty_program()
		self.assertFalse(walk_in.loyalty_program)

	def test_the_programmes_are_not_read_from_the_web_without_the_right_to_the_customer(self):
		self.assertNotIn(customer_module.get_loyalty_programs, frappe.whitelisted)
		self.assertIn(sales_invoice.get_loyalty_programs, frappe.whitelisted)
		customer = self._customer("Zz Anna")
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		self.assertRaises(frappe.PermissionError, sales_invoice.get_loyalty_programs, customer.name)
