# //// Neoffice — added file (no upstream equivalent)
"""The opening stock of an article in a company whose chart of accounts has no « Temporary » account, as every Swiss one."""

import frappe

from erpnext.stock.doctype.item.item import make_opening_stock_entry
from erpnext.stock.doctype.item.test_item import make_item
from erpnext.tests.utils import ERPNextTestSuite

COMPANY = "_Test Company"
WAREHOUSE = "_Test Warehouse - _TC"


class TestTheOpeningStockOfASwissCompany(ERPNextTestSuite):
	def setUp(self):
		for name in frappe.get_all("Account", {"company": COMPANY, "account_type": "Temporary"}, pluck="name"):
			frappe.db.set_value("Account", name, "account_type", "")

	def entries(self, item):
		return frappe.get_all(
			"Stock Ledger Entry",
			filters={"item_code": item, "is_cancelled": 0},
			fields=["voucher_type", "actual_qty", "valuation_rate", "warehouse"],
		)

	def an_article(self, name, **values):
		return make_item(
			name,
			{
				"is_stock_item": 1,
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}),
				"item_defaults": [{"company": COMPANY, "default_warehouse": WAREHOUSE}],
				**values,
			},
		)

	def test_the_article_is_made_and_its_stock_is_received(self):
		item = self.an_article("_Test Swiss Opening Stock", opening_stock=5, valuation_rate=100)
		(entry,) = self.entries(item.name)
		self.assertEqual(
			(entry.voucher_type, entry.actual_qty, entry.valuation_rate, entry.warehouse),
			("Stock Entry", 5, 100, WAREHOUSE),
		)

	def test_the_selling_price_is_the_last_resort(self):
		item = self.an_article("_Test Swiss Opening Stock Selling", opening_stock=2, standard_rate=189)
		(entry,) = self.entries(item.name)
		self.assertEqual((entry.actual_qty, entry.valuation_rate), (2, 189))

	def test_the_button_of_an_existing_article_receives_its_stock_too(self):
		item = self.an_article("_Test Swiss Opening Stock Later")
		made = make_opening_stock_entry(item.name, COMPANY, 3, 40, WAREHOUSE)
		self.assertTrue(frappe.db.exists("Stock Entry", made))
		(entry,) = self.entries(item.name)
		self.assertEqual((entry.actual_qty, entry.valuation_rate), (3, 40))
