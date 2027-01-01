# //// Neoffice — added file (no upstream equivalent): the tests of frappe/erpnext#71357, still open there, on documents
# //// that are never saved. Drop it with the other marks of #71357 when upstream merges its own.
"""The VAT of a freight charge sits on the account of the VAT of the goods: two rows, one account. ERPNext 16 kept one rate
per account, the last row's, and the goods were sold without VAT (neoffice-maintenance#4384)."""

import json

from frappe.tests.roles import as_role
from frappe.utils import flt

from erpnext.accounts.doctype.purchase_invoice.test_purchase_invoice import make_purchase_invoice
from erpnext.accounts.doctype.sales_invoice.test_sales_invoice import create_sales_invoice
from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals
from erpnext.tests.utils import ERPNextTestSuite

VAT = "_Test Account VAT - _TC"
FREIGHT = "Freight and Forwarding Charges - _TC"
COST_CENTER = "_Test Cost Center - _TC"


def percent(rate, **more):
	return {"charge_type": "On Net Total", "rate": rate, "account_head": VAT, **more}


def amount(value, account=VAT):
	return {"charge_type": "Actual", "tax_amount": value, "account_head": account}


class TestTaxRowsSharingAnAccount(ERPNextTestSuite):
	def sell(self, *taxes):
		invoice = create_sales_invoice(rate=1000, do_not_save=True)
		for tax in taxes:
			invoice.append("taxes", {"cost_center": COST_CENTER, "description": "Tax", **tax})
		with as_role("accountant"):
			calculate_taxes_and_totals(invoice)
		return invoice

	def buy(self, *taxes, prices=(1000,)):
		invoice = make_purchase_invoice(rate=prices[0], qty=1, do_not_save=True)
		for price in prices[1:]:
			invoice.append("items", {**invoice.items[0].as_dict(), "name": None, "idx": None, "rate": price})
		invoice.set("taxes", [])
		for tax in taxes:
			row = {"category": "Valuation and Total", "cost_center": COST_CENTER, "description": "Tax"}
			invoice.append("taxes", {**row, **tax})
		with as_role("accountant"):
			calculate_taxes_and_totals(invoice)
			invoice.update_valuation_rate()
		return invoice

	def assert_taxes(self, invoice, amounts, total):
		self.assertEqual([flt(tax.tax_amount, 2) for tax in invoice.taxes], amounts)
		self.assertEqual(flt(invoice.grand_total, 2), total)

	def test_the_goods_keep_their_vat_beside_a_freight_that_bears_its_own(self):
		invoice = self.sell(percent(8.1), amount(92.51, FREIGHT), amount(7.49))
		self.assert_taxes(invoice, [81, 92.51, 7.49], 1181)

	def test_prices_that_include_the_vat_keep_it_too(self):
		invoice = self.sell(percent(8.1, included_in_print_rate=1), amount(92.51, FREIGHT), amount(7.49))
		self.assert_taxes(invoice, [74.93, 92.51, 7.49], 1100)

	def test_two_rates_on_one_account_are_each_charged(self):
		invoice = self.sell(percent(2), percent(5))
		self.assert_taxes(invoice, [20, 50], 1070)
		self.assertEqual(json.loads(invoice.items[0].item_tax_rate), {})

	def test_an_account_on_one_row_is_still_in_the_map(self):
		invoice = self.sell(percent(8.1), amount(100, FREIGHT))
		self.assert_taxes(invoice, [81, 100], 1181)
		self.assertEqual(json.loads(invoice.items[0].item_tax_rate)[VAT], 8.1)

	def test_a_purchase_is_valued_with_each_row(self):
		self.assertEqual(self.buy(percent(2), percent(5)).items[0].item_tax_amount, 70)

	def test_each_line_of_a_purchase_is_valued_with_each_row(self):
		"""The last line takes what is left: only the others read the rate of each row."""
		invoice = self.buy(percent(2), percent(5), prices=(600, 400))
		self.assertEqual([item.item_tax_amount for item in invoice.items], [42, 28])

	def test_a_row_an_item_template_wrote_values_no_other_item(self):
		self.assertEqual(self.buy(percent(0, set_by_item_tax_template=1)).items[0].item_tax_amount, 0)
