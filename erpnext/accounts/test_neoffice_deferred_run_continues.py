# //// Neoffice — added file (no upstream equivalent)
"""One company in error no longer stops the monthly deferred run for the companies after it
(bvisible/neoffice-maintenance#3438).

On the 1st of each month the scheduler's process_deferred_accounting books, company by company, the share of every
invoice whose service is spread over months. When the month has no fiscal year for a company, its run is refused.
Upstream's loop ended there until v15.129.5 / v16.64.1: the companies after it were not booked that month. It now keeps
each company apart (rolled back, no process left, an Error Log on the company) and goes on; what stays ours, and is
held here, is that a person is told by mail, once per run that failed and for that company only.

Real companies, invoices and ledger entries: the run commits, so everything made here is removed at the end.
"""

from unittest import mock

import frappe

from erpnext.accounts.deferred_revenue import process_deferred_accounting
from erpnext.tests.utils import ERPNextTestSuite  # it brings what a company needs, even when this file is played first

PREFIX = "_Test Deferred Run"
FAILING = f"{PREFIX} A"  # no fiscal year for the month to book: its share fails
BOOKED = f"{PREFIX} B"  # a fiscal year for every date: its share is booked
ABBR = {FAILING: "TDRA", BOOKED: "TDRB"}
CUSTOMER = f"{PREFIX} Customer"
ITEM = f"{PREFIX} Service"
PRICE_LIST = f"{PREFIX} Prices"
# Years no site holds: erpnext's own test fiscal years stop at 2050.
YEARS = {f"{PREFIX} 2052": ("2052", [FAILING, BOOKED]), f"{PREFIX} 2053": ("2053", [BOOKED])}
INVOICED_ON = "2052-12-15"
SERVICE_START, SERVICE_END = "2053-01-01", "2053-12-31"
RUN_ON = "2053-02-01"  # the 1st of the month after the first month of service
BOOKED_ON = "2053-01-31"
AUTOMATIC = "automatically_process_deferred_accounting_entry"  # off, the run books nothing


class TestTheDeferredRun(ERPNextTestSuite):  # role-check: ok the scheduler runs this job as Administrator
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.automatic = frappe.db.get_single_value("Accounts Settings", AUTOMATIC)
		frappe.db.set_single_value("Accounts Settings", AUTOMATIC, 1)
		_clean()
		try:
			for company in (FAILING, BOOKED):
				_make_company(company)
			for name, (year, companies) in YEARS.items():
				_make_fiscal_year(name, year, companies)
			customer, item = _make_customer_item_and_prices()
			cls.invoices = {company: _make_invoice(company, customer, item) for company in (FAILING, BOOKED)}
		except Exception:
			frappe.db.rollback()
			_clean()
			frappe.db.set_single_value("Accounts Settings", AUTOMATIC, cls.automatic)
			frappe.db.commit()
			raise
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.db.rollback()
		_clean()
		frappe.db.set_single_value("Accounts Settings", AUTOMATIC, cls.automatic)
		frappe.db.commit()
		super().tearDownClass()

	def test_a_company_in_error_does_not_stop_the_companies_after_it(self):
		with (
			mock.patch.object(frappe, "get_all", side_effect=_the_two_companies(frappe.get_all)),
			mock.patch("erpnext.accounts.deferred_revenue.today", return_value=RUN_ON),
			mock.patch("erpnext.accounts.deferred_revenue.sendmail_to_system_managers") as mail,
		):
			try:
				process_deferred_accounting()
			except Exception as e:
				self.fail(f"the run stopped at the company in error: {e!r}")

		self.assertTrue(_booked(self.invoices[BOOKED]), "the company after the one in error is booked")
		self.assertFalse(_booked(self.invoices[FAILING]))

		self.assertFalse(
			frappe.db.exists("Process Deferred Accounting", {"company": FAILING}),
			"nothing is left of the run that failed: it is made again once the fiscal year exists",
		)
		failed = frappe.get_all(
			"Error Log", filters={"reference_doctype": "Company", "reference_name": FAILING}, fields=["method"]
		)
		self.assertEqual(len(failed), 2, "the income run and the expense run are both in the Error Log")
		self.assertFalse(
			frappe.db.exists("Error Log", {"reference_doctype": "Company", "reference_name": BOOKED})
		)
		self.assertEqual(
			sorted(call.args[0] for call in mail.call_args_list),
			sorted(log.method for log in failed),
			"one mail for each run that failed, and none for the company that is booked",
		)
		for call in mail.call_args_list:
			self.assertIn(FAILING, call.args[0])


def _the_two_companies(get_all):
	"""The run meets the company in error first, then the other one; the site's own companies are left out of it."""

	def companies(doctype, *args, **kwargs):
		if doctype == "Company" and not args and not kwargs:
			return [frappe._dict(name=FAILING), frappe._dict(name=BOOKED)]
		return get_all(doctype, *args, **kwargs)

	return companies


def _booked(invoice):
	return frappe.db.exists(
		"GL Entry",
		{
			"voucher_no": invoice,
			"against_voucher_type": "Process Deferred Accounting",
			"posting_date": BOOKED_ON,
			"is_cancelled": 0,
		},
	)


def _make_company(name):
	frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": name,
			"abbr": ABBR[name],
			"default_currency": "CHF",
			"country": "Switzerland",
			"create_chart_of_accounts_based_on": "Standard Template",
			"chart_of_accounts": "Standard",
		}
	).insert()


def _make_fiscal_year(name, year, companies):
	frappe.get_doc(
		{
			"doctype": "Fiscal Year",
			"year": name,
			"year_start_date": f"{year}-01-01",
			"year_end_date": f"{year}-12-31",
			"companies": [{"company": company} for company in companies],
		}
	).insert()


def _make_customer_item_and_prices():
	"""Named the way the site names them (a naming series, on some): the names are returned."""
	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": CUSTOMER,
			"customer_type": "Company",
			"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}),
			"territory": frappe.db.get_value("Territory", {"is_group": 0}),
		}
	).insert()
	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": ITEM,
			"item_name": ITEM,
			"item_group": frappe.db.get_value("Item Group", {"is_group": 0}),
			"stock_uom": "Nos",
			"is_stock_item": 0,
			"enable_deferred_revenue": 1,
			"no_of_months": 12,
		}
	).insert()
	frappe.get_doc(
		{
			"doctype": "Price List",
			"price_list_name": PRICE_LIST,
			"currency": "CHF",
			"selling": 1,
			"enabled": 1,
		}
	).insert()
	return customer.name, item.name


def _deferred_account(company):
	parent = frappe.db.get_value(
		"Account", {"company": company, "root_type": "Liability", "is_group": 1}, order_by="lft"
	)
	return (
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": f"{PREFIX} Revenue",
				"parent_account": parent,
				"company": company,
				"is_group": 0,
			}
		)
		.insert()
		.name
	)


def _make_invoice(company, customer, item):
	defaults = frappe.get_cached_value(
		"Company",
		company,
		["default_receivable_account", "default_income_account", "cost_center"],
		as_dict=True,
	)
	invoice = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"company": company,
			"customer": customer,
			"set_posting_time": 1,
			"posting_date": INVOICED_ON,
			"due_date": INVOICED_ON,
			"currency": "CHF",
			"conversion_rate": 1,
			"selling_price_list": PRICE_LIST,
			"price_list_currency": "CHF",
			"plc_conversion_rate": 1,
			"debit_to": defaults.default_receivable_account,
			"items": [
				{
					"item_code": item,
					"qty": 1,
					"rate": 1200,
					"uom": "Nos",
					"income_account": defaults.default_income_account,
					"cost_center": defaults.cost_center,
					"enable_deferred_revenue": 1,
					"deferred_revenue_account": _deferred_account(company),
					"service_start_date": SERVICE_START,
					"service_end_date": SERVICE_END,
				}
			],
		}
	).insert()
	invoice.submit()
	return invoice.name


def _clean():
	"""Everything this file makes, in the order the links allow; nothing else is touched."""
	companies = [FAILING, BOOKED]
	processes = frappe.get_all(
		"Process Deferred Accounting", filters={"start_date": SERVICE_START}, pluck="name"
	)
	if processes:
		frappe.db.delete("Error Log", {"reference_name": ["in", processes]})
		frappe.db.delete("Process Deferred Accounting", {"name": ["in", processes]})
	frappe.db.delete("Error Log", {"reference_doctype": "Company", "reference_name": ["in", companies]})
	for doctype in ("GL Entry", "Payment Ledger Entry"):
		frappe.db.delete(doctype, {"company": ["in", companies]})
	for invoice in frappe.get_all("Sales Invoice", filters={"company": ["in", companies]}, pluck="name"):
		frappe.db.set_value("Sales Invoice", invoice, "docstatus", 2, update_modified=False)
		frappe.delete_doc("Sales Invoice", invoice, force=1, ignore_on_trash=True, delete_permanently=True)
	for name in YEARS:
		if frappe.db.exists("Fiscal Year", name):
			frappe.delete_doc("Fiscal Year", name, force=1, delete_permanently=True)
	# What the apps' hooks made for these companies on the way (a loyalty entry of the invoice...), whatever the app.
	links = frappe.get_all(
		"DocField", filters={"fieldtype": "Link", "options": "Company"}, fields=["parent", "fieldname"]
	) + frappe.get_all(
		"Custom Field",
		filters={"fieldtype": "Link", "options": "Company"},
		fields=["dt as parent", "fieldname"],
	)
	for link in links:
		if (
			link.parent != "Company"
			and frappe.db.table_exists(link.parent)
			and not frappe.get_meta(link.parent).issingle
		):
			frappe.db.delete(link.parent, {link.fieldname: ["in", companies]})
	for company in companies:
		if frappe.db.exists("Company", company):
			frappe.delete_doc("Company", company, force=1, delete_permanently=True)
	for doctype, field, value in (
		("Item", "item_name", ITEM),
		("Customer", "customer_name", CUSTOMER),
		("Price List", "price_list_name", PRICE_LIST),
	):
		for name in frappe.get_all(doctype, filters={field: value}, pluck="name"):
			frappe.delete_doc(doctype, name, force=1, delete_permanently=True)
