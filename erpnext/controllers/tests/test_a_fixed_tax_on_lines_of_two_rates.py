# //// Neoffice — added file (no upstream equivalent)
"""A tax of a fixed amount on a document whose lines have two rates on its account: a sale at two VAT rates with a VAT on its
shipping, its payment fee or its surcharge. ERPNext 16 refused it."""

import frappe

from erpnext.tests.utils import ERPNextTestSuite, change_settings

VAT = "_Test Account VAT - _TC"


class TestAFixedTaxOnLinesOfTwoRates(ERPNextTestSuite):
	def template(self, rate):
		return (
			frappe.get_doc(
				{
					"doctype": "Item Tax Template",
					"title": f"_Test Fixed Tax {rate}",
					"company": "_Test Company",
					"taxes": [{"tax_type": VAT, "tax_rate": rate}],
				}
			)
			.insert(ignore_if_duplicate=True)
			.name
		)

	def sale(self, *rates):
		line = {
			"item_code": "_Test Item",
			"qty": 1,
			"rate": 100,
			"income_account": "Sales - _TC",
			"expense_account": "Cost of Goods Sold - _TC",
			"cost_center": "_Test Cost Center - _TC",
		}
		return frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"customer": "_Test Customer",
				"company": "_Test Company",
				"currency": "INR",
				"conversion_rate": 1,
				"disable_rounded_total": 1,
				"items": [{**line, "item_tax_template": self.template(rate)} for rate in rates],
				"taxes": [
					{
						"charge_type": "Actual",
						"account_head": VAT,
						"cost_center": "_Test Cost Center - _TC",
						"description": "VAT on the shipping",
						"tax_amount": 10,
					}
				],
			}
		)

	@change_settings("Selling Settings", {"allow_multiple_items": 1})
	def test_the_document_is_kept_and_every_line_has_its_share(self):
		doc = self.sale(8, 0).insert()
		self.assertEqual((doc.taxes[0].tax_amount, doc.grand_total), (10, 210))
		self.assertEqual([row.amount for row in doc.item_wise_tax_details], [5, 5])
		doc.submit()
		self.assertEqual(doc.docstatus, 1)

	@change_settings("Selling Settings", {"allow_multiple_items": 1})
	def test_lines_at_zero_alone_are_as_upstream(self):
		doc = self.sale(0, 0).insert()
		self.assertEqual((doc.taxes[0].tax_amount, doc.grand_total), (10, 210))
