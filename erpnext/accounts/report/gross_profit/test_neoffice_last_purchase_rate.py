# //// Neoffice — added file (no upstream equivalent): the cost of an item without stock is its last purchase rate. Two
# //// purchases of the same day at two prices gave one or the other, and the margin changed at each opening of the report
# //// (neoffice-maintenance#4285).
import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.accounts.report.gross_profit.gross_profit import GrossProfitGenerator

DAY = "2026-02-09"
EARLIER = "2026-02-08"


class TestTheLastPurchaseRateIsOneRate(FrappeTestCase):
	"""The rows are written as they are stored, in a transaction taken back: the query reads two tables and nothing else.

	Each case is played twice, the names of its lines in one order then in the other: a database that keeps the first line it
	meets, or the last, among equals, is wrong in one of the two."""

	def tearDown(self):
		frappe.db.rollback()

	def buy(self, item_code, lines):
		"""lines: (invoice, day, rank in the invoice, name of the line, rate)."""
		for invoice, day, idx, line, rate in lines:
			if not frappe.db.exists("Purchase Invoice", invoice):
				frappe.get_doc(
					{"doctype": "Purchase Invoice", "name": invoice, "posting_date": day, "docstatus": 1}
				).db_insert()
			frappe.get_doc(
				{
					"doctype": "Purchase Invoice Item",
					"name": f"{item_code}-{line}",
					"parent": invoice,
					"parenttype": "Purchase Invoice",
					"parentfield": "items",
					"idx": idx,
					"docstatus": 1,
					"item_code": item_code,
					"base_rate": rate,
					"base_net_rate": rate,  # the one ERPNext 16 reads
					"conversion_factor": 1,
				}
			).db_insert()

	def last_rate(self, item_code):
		report = object.__new__(GrossProfitGenerator)
		report.filters = frappe._dict(to_date="2026-12-31")
		return report.query_last_purchase_rate(item_code, frappe._dict())

	def test_two_invoices_of_the_same_day_give_the_rate_of_the_last_one(self):
		for item_code, lines in (("_Test Neo 4285 A", "abc"), ("_Test Neo 4285 B", "cba")):
			with self.subTest(item_code):
				self.buy(
					item_code,
					[
						(f"{item_code}-1", DAY, 1, lines[0], 36.5),
						(f"{item_code}-2", DAY, 1, lines[1], 219),
						(f"{item_code}-3", DAY, 1, lines[2], 7167.14),
					],
				)
				self.assertEqual(self.last_rate(item_code), 7167.14)

	def test_an_invoice_that_carries_the_item_twice_gives_the_rate_of_its_last_line(self):
		for item_code, lines in (("_Test Neo 4285 C", "ab"), ("_Test Neo 4285 D", "ba")):
			with self.subTest(item_code):
				self.buy(
					item_code,
					[(f"{item_code}-1", DAY, 1, lines[0], 36.5), (f"{item_code}-1", DAY, 2, lines[1], 219)],
				)
				self.assertEqual(self.last_rate(item_code), 219)

	def test_the_day_still_comes_before_the_name(self):
		self.buy(
			"_Test Neo 4285 E",
			[
				("_Test Neo 4285 E-1", DAY, 1, "a", 100),
				("_Test Neo 4285 E-2", EARLIER, 1, "b", 50),
			],
		)
		self.assertEqual(self.last_rate("_Test Neo 4285 E"), 100)
