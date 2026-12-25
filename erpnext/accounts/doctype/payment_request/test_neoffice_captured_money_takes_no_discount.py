# //// Neoffice — added file (no upstream equivalent). A gateway took the whole amount while an early
# //// payment discount runs: the payment is booked whole. Upstream took the discount off it, and refused it to a company
# //// without a discount account, the buyer charged (neoffice-maintenance#3945).
import frappe
from frappe.tests.roles import as_role
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, getdate, nowdate

from erpnext.accounts.utils import get_fiscal_years

test_dependencies = ["Sales Invoice"]


class TestCapturedMoneyTakesNoDiscount(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.cash, self.company, currency = next(
			(account.name, account.company, account.account_currency)
			for account in frappe.get_all(
				"Account",
				{"account_type": ["in", ["Cash", "Bank"]], "is_group": 0, "disabled": 0},
				["name", "company", "account_currency"],
			)
			if account.account_currency
			== frappe.get_cached_value("Company", account.company, "default_currency")
			and get_fiscal_years(nowdate(), company=account.company, boolean=True)
			and frappe.get_cached_value("Company", account.company, "default_receivable_account")
		)
		customer = frappe.new_doc("Customer")
		customer.customer_name = f"_T Captured {frappe.generate_hash(length=8)}"
		customer.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0})
		customer.territory = frappe.db.get_value("Territory", {"is_group": 0})
		customer.insert(ignore_mandatory=True)
		item = frappe.new_doc("Item")
		item.item_code = customer.customer_name
		item.item_group = frappe.db.get_value("Item Group", {"is_group": 0})
		item.stock_uom = "Nos" if frappe.db.exists("UOM", "Nos") else frappe.db.get_value("UOM", {})
		item.is_stock_item = 0
		item.insert(ignore_mandatory=True)
		income = frappe.get_cached_value(
			"Company", self.company, "default_income_account"
		) or frappe.db.get_value(
			"Account", {"company": self.company, "root_type": "Income", "is_group": 0, "disabled": 0}
		)
		self.invoice = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": self.company,
				"customer": customer.name,
				"currency": currency,
				"posting_date": nowdate(),
				"due_date": nowdate(),
				"items": [{"item_code": item.name, "qty": 1, "rate": 100, "income_account": income}],
			}
		).insert()
		self.invoice.submit()
		# « 2 % within 10 days », still running, as the terms of the invoice would have written it.
		term = {"discount_type": "Percentage", "discount": 2, "discount_date": add_days(nowdate(), 10)}
		frappe.db.set_value("Payment Schedule", {"parent": self.invoice.name}, term)
		self.due = flt(self.invoice.outstanding_amount)

	def assert_booked_whole(self, reference_no):
		entry = frappe.get_doc("Payment Entry", {"reference_no": reference_no, "docstatus": 1})
		self.assertEqual((flt(entry.paid_amount), entry.deductions), (self.due, []))
		self.assertEqual(getdate(entry.reference_date), getdate())
		self.assertEqual(frappe.db.get_value("Sales Invoice", self.invoice.name, "outstanding_amount"), 0)

	def a_request(self):
		request = frappe.get_doc(
			{
				"doctype": "Payment Request",
				"payment_request_type": "Inward",
				"company": self.company,
				"reference_doctype": "Sales Invoice",
				"reference_name": self.invoice.name,
				"party_type": "Customer",
				"party": self.invoice.customer,
				"currency": self.invoice.currency,
				"grand_total": self.due,
				"payment_account": self.cash,
				"mute_email": 1,
			}
		)
		with as_role("head_accountant"):
			request.insert()
			request.submit()
		return request

	def test_what_the_gateway_took_is_booked_whole(
		self,
	):  # role-check: ok the gateway confirms the payment, no person acts
		request = self.a_request()
		request.run_method("on_payment_authorized", "Completed")
		self.assert_booked_whole(request.name)

	def test_a_draft_prepared_from_the_request_keeps_the_offer(self):
		request = self.a_request()
		with as_role("head_accountant"):
			entry = request.create_payment_entry(submit=False)
		self.assertLess(flt(entry.paid_amount), self.due)
