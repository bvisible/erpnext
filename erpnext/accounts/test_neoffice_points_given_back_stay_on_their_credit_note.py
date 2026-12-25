# //// Neoffice — added file (no upstream equivalent): the points a credit note gives back are booked where its total and its payments are,
# on itself when it keeps its own balance, on its sale otherwise. ERPNext always booked them on the sale (25.12.2026).
import frappe
from frappe.tests.utils import FrappeTestCase


class TestNeofficePointsGivenBackStayOnTheirCreditNote(FrappeTestCase):
	def booked_on(self, **how):
		invoice = frappe.new_doc("Sales Invoice")
		invoice.update(
			# //// Frappe 16: ERPNext 16 books nothing without a number of points
			{
				"name": "NOTE",
				"redeem_loyalty_points": 1,
				"loyalty_points": -100,
				"loyalty_amount": -10,
				"debit_to": "DEBTORS",
				**how,
			}
		)
		lines = []
		# What a line of the ledger is made of, without the accounts and the fiscal years of a company
		invoice.get_gl_dict = lambda args, *more, **others: frappe._dict(args)
		invoice.make_loyalty_point_redemption_gle(lines)
		customer, points = lines
		self.assertEqual((customer.credit, points.debit), (-10, -10))
		return customer.against_voucher

	def test_they_are_on_the_document_that_holds_the_balance(self):
		note = {"is_return": 1, "return_against": "SALE"}
		self.assertEqual(self.booked_on(**note, update_outstanding_for_self=1), "NOTE")
		self.assertEqual(self.booked_on(**note, update_outstanding_for_self=0), "SALE")
		self.assertEqual(
			self.booked_on(**{**note, "return_against": None}, update_outstanding_for_self=0), "NOTE"
		)

	def test_those_that_pay_a_sale_are_on_the_sale(self):
		self.assertEqual(self.booked_on(loyalty_amount=-10), "NOTE")
