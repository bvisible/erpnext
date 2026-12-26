# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

from unittest.mock import patch

import frappe

from erpnext.accounts.doctype.purchase_invoice.test_purchase_invoice import make_purchase_invoice
from erpnext.patches.v15_0.migrate_old_item_wise_tax_detail_data_to_table import (
	ItemTax,
	compile_docs,
	execute,  # //// Neoffice — for the test of a site without the old column
	get_doc_details,
	get_items_for_docs,
)
from erpnext.tests.utils import ERPNextTestSuite

ITEM_COLUMN = ("Purchase Invoice Item", "apply_tds")
PARENT_COLUMN = ("Purchase Invoice", "base_tax_withholding_net_total")


class TestMigrateOldItemWiseTaxDetailData(ERPNextTestSuite):
	def test_withholding_is_allocated_when_legacy_columns_are_missing(self):
		"""Databases without the withholding columns must still spread an Actual TDS row over the items."""
		invoice = self.make_invoice()
		doc = self.compile_invoice(invoice, removed_columns={ITEM_COLUMN, PARENT_COLUMN})

		self.assertEqual({item.apply_tds for item in doc["items"]}, {1})
		self.assertEqual(doc.base_tax_withholding_net_total, 400)
		self.assertEqual(self.allocated_amounts(doc), [-30.0, -10.0])

	def test_withholding_base_skips_exempt_items_when_parent_column_is_missing(self):
		"""Without the parent column the base is the TDS items' total, so exempt items don't dilute it."""
		invoice = self.make_invoice()
		frappe.db.set_value("Purchase Invoice Item", invoice.items[1].name, "apply_tds", 0)
		doc = self.compile_invoice(invoice, removed_columns={PARENT_COLUMN})

		self.assertEqual(doc.base_tax_withholding_net_total, 100)
		self.assertEqual(self.allocated_amounts(doc), [-40.0, 0.0])

	def test_withholding_share_is_not_reused_by_later_actual_rows(self):
		"""An Actual row after the TDS row is still spread by each item's share of the net total."""
		invoice = self.make_invoice()
		frappe.db.set_value("Purchase Invoice Item", invoice.items[1].name, "apply_tds", 0)
		freight_row = frappe._dict(
			name="freight-row",
			parent=invoice.name,
			parenttype="Purchase Invoice",
			docstatus=1,
			charge_type="Actual",
			account_head="_Test Account Shipping Charges - _TC",
			rate=0,
			base_tax_amount_after_discount_amount=20,
			add_deduct_tax="Add",
		)
		doc = self.compile_invoice(invoice, removed_columns={PARENT_COLUMN}, extra_taxes=[freight_row])
		details = ItemTax().get_item_wise_tax_details(doc)

		amounts = {(row.tax_row, row.item_row): row.amount for row in details}
		first_item, second_item = (item.name for item in invoice.items)
		self.assertEqual(amounts[("tds-row", first_item)], -40.0)
		self.assertEqual(amounts[("tds-row", second_item)], 0.0)
		self.assertEqual(amounts[("freight-row", first_item)], 5.0)
		self.assertEqual(amounts[("freight-row", second_item)], 15.0)

	# //// Neoffice — an article on two lines at two VAT rates: each line keeps its own tax, and the lines add up to the invoice's
	def test_one_article_at_two_rates_keeps_the_tax_of_each_line(self):
		reduced, standard = "VAT 2.6% - _TC", "VAT 8.1% - _TC"

		def tax(name, account, amount):
			return frappe._dict(
				name=name,
				parent="PINV-TWO-RATES",
				parenttype="Purchase Invoice",
				docstatus=1,
				charge_type="On Net Total",
				account_head=account,
				rate=0,
				base_tax_amount_after_discount_amount=amount,
				add_deduct_tax="Add",
				item_wise_tax_detail=frappe.as_json({"Food": [0.0, amount]}),
			)

		def line(name, net, rates):
			return frappe._dict(
				name=name, item_code="Food", base_net_amount=net, qty=1, item_tax_rate=frappe.as_json(rates)
			)

		doc = frappe._dict(
			name="PINV-TWO-RATES",
			doctype="Purchase Invoice",
			tax_doctype="Purchase Taxes and Charges",
			company="_Test Company",
			base_net_total=300,
			taxes=[tax("standard-row", standard, 16.2), tax("reduced-row", reduced, 2.6)],
			items=[
				line("reduced-line", 100, {standard: 0, reduced: 2.6}),
				line("standard-line", 200, {standard: 8.1, reduced: 0}),
			],
		)
		amounts = {
			(row.item_row, row.tax_row): row.amount for row in ItemTax().get_item_wise_tax_details(doc)
		}

		self.assertEqual(amounts[("reduced-line", "reduced-row")], 2.6)
		self.assertEqual(amounts[("reduced-line", "standard-row")], 0)
		self.assertEqual(amounts[("standard-line", "standard-row")], 16.2)
		self.assertEqual(amounts[("standard-line", "reduced-row")], 0)

	# //// Neoffice — the patch plays again on every site: one born in Frappe 16 has no column to read
	def test_a_site_without_the_old_column_has_nothing_to_move(self):
		with patch.object(frappe.db, "has_column", return_value=False), patch.object(
			frappe, "get_all", side_effect=AssertionError("read")
		):
			execute()

	def make_invoice(self):
		invoice = make_purchase_invoice(qty=1, rate=100, do_not_submit=True)
		second_item = frappe.copy_doc(invoice.items[0])
		second_item.update({"item_code": "_Test Item 2", "item_name": "_Test Item 2", "rate": 300})
		invoice.append("items", second_item)
		invoice.items[0].apply_tds = 1
		invoice.items[1].apply_tds = 1
		invoice.submit()
		return invoice

	def compile_invoice(self, invoice, removed_columns, extra_taxes=()):
		has_column = frappe.db.has_column
		with patch.object(
			frappe.db,
			"has_column",
			side_effect=lambda doctype, column: (doctype, column) not in removed_columns
			and has_column(doctype, column),
		):
			items = get_items_for_docs([invoice.name], "Purchase Invoice")
			doc_info = get_doc_details([invoice.name], "Purchase Invoice")

		tds_row = frappe._dict(
			name="tds-row",
			parent=invoice.name,
			parenttype="Purchase Invoice",
			docstatus=1,
			charge_type="Actual",
			account_head="_Test Account Excise Duty - _TC",
			rate=0,
			base_tax_amount_after_discount_amount=40,
			add_deduct_tax="Deduct",
			is_tax_withholding_account=1,
		)
		return next(
			iter(
				compile_docs(
					doc_info, [tds_row, *extra_taxes], items, "Purchase Invoice", "Purchase Taxes and Charges"
				)
			)
		)

	def allocated_amounts(self, doc):
		return sorted(row.amount for row in ItemTax().get_item_wise_tax_details(doc))
