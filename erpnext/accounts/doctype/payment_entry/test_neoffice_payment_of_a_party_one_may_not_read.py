# //// Neoffice — added file (no upstream equivalent). An accountant without an HR role may choose an employee and not read the
# //// file. With « Show Party Balance » ticked (upstream's patch ticks it on every site that existed), upstream's get_balance_on
# //// refused every payment of an employee they wrote: neoffice-maintenance#4028.
import frappe
from frappe.tests.roles import as_role
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from erpnext.accounts.utils import get_fiscal_years


class TestThePaymentOfAPartyOneMayNotRead(FrappeTestCase):
	def setUp(self):
		self.company = next(
			company
			for company in frappe.get_all(
				"Account",
				{"account_type": "Cash", "is_group": 0, "disabled": 0},
				pluck="company",
				distinct=True,
			)
			if get_fiscal_years(nowdate(), company=company, boolean=True)
		)
		company = frappe.get_cached_doc("Company", self.company)
		self.employee = self._an_employee()
		accounts = {
			"company": self.company,
			"is_group": 0,
			"disabled": 0,
			"account_currency": company.default_currency,
		}
		self.cash = frappe.db.get_value("Account", {**accounts, "account_type": "Cash"})
		self.payable = company.default_payable_account or frappe.db.get_value(
			"Account", {**accounts, "account_type": "Payable"}
		)
		self.cost_center = company.cost_center
		self._show_the_balance(1)
		# the accountant chooses an employee, as on our sites: upstream gives accountants no right at all on the file
		if not frappe.db.exists("Custom DocPerm", {"parent": "Employee", "role": "Accounts User"}):
			frappe.permissions.add_permission("Employee", "Accounts User", 0, "select")
			frappe.permissions.update_permission_property("Employee", "Accounts User", 0, "read", 0)

	def _an_employee(self):
		gender = frappe.db.get_value("Gender", {}) or frappe.new_doc("Gender", gender="Other").insert().name
		employee = frappe.new_doc("Employee")
		employee.update(
			{
				"first_name": f"Payment Of An Employee {frappe.generate_hash(length=8)}",
				"company": self.company,
				"gender": gender,
				"date_of_birth": "1990-05-08",
				"date_of_joining": "2020-01-01",
				"status": "Active",
			}
		)
		return employee.insert(ignore_mandatory=True).name

	def _show_the_balance(self, shown):
		frappe.db.set_single_value("Accounts Settings", "show_party_balance", shown)

	def _payment(self):
		entry = frappe.new_doc("Payment Entry")
		entry.update(
			{
				"payment_type": "Pay",
				"company": self.company,
				"posting_date": nowdate(),
				"party_type": "Employee",
				"party": self.employee,
				"paid_from": self.cash,
				"paid_to": self.payable,
				"paid_amount": 12.5,
				"received_amount": 12.5,
				"source_exchange_rate": 1,
				"target_exchange_rate": 1,
				"cost_center": self.cost_center,
				"reference_no": "expense-claim",
				"reference_date": nowdate(),
			}
		)
		return entry

	def test_the_payment_of_an_employee_is_written_without_the_balance(self):
		with as_role("accountant"):
			self.assertFalse(frappe.has_permission("Employee", "read", self.employee))
			entry = self._payment()
			entry.insert()

		self.assertEqual(entry.party, self.employee)
		self.assertFalse(entry.party_balance)

	def test_who_reads_the_party_is_still_shown_its_balance(self):
		entry = self._payment()
		entry.insert()
		entry.submit()

		following = self._payment()
		following.setup_party_account_field()
		following.set_missing_values()

		self.assertEqual(following.party_balance, 12.5)
