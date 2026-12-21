# //// Neoffice — added file (no upstream equivalent)
"""What ERPNext 16 changed in a payment request, and we keep as it was: who is e-mailed at the submission, what a shop's
paid order gives."""

from unittest.mock import patch

import frappe

from erpnext.accounts.doctype.payment_request.payment_request import make_payment_request
from erpnext.accounts.doctype.payment_request.test_payment_request import (
	PAYMENT_URL,
	make_shopping_cart_order,
	payment_gateways,
	payment_method,
)
from erpnext.accounts.doctype.sales_invoice.test_sales_invoice import create_sales_invoice
from erpnext.tests.utils import ERPNextTestSuite

REQUEST = "erpnext.accounts.doctype.payment_request.payment_request"


class TestPaymentRequestAsOnErpnext15(ERPNextTestSuite):
	def setUp(self):
		for record in (*payment_gateways, *payment_method):
			filters = {
				key: record[key] for key in ("gateway", "payment_gateway", "currency", "company") if key in record
			}
			if not frappe.db.exists(record["doctype"], filters):
				frappe.get_doc(record).insert(ignore_permissions=True)
		self.sent = self.enterContext(patch(f"{REQUEST}.PaymentRequest.send_email", return_value=None))
		self.opened = self.enterContext(
			patch(f"{REQUEST}.PaymentRequest.get_payment_url", return_value=PAYMENT_URL)
		)
		self.enterContext(patch(f"{REQUEST}._get_payment_gateway_controller"))

	def request_of_a_shop(self, order):
		"""A request as the shops make it: by hand, with the gateway the buyer chose, and nothing of `mute_email`."""
		request = frappe.get_doc(
			{
				"doctype": "Payment Request",
				"payment_request_type": "Inward",
				"payment_gateway_account": "_Test Gateway - INR - _TC",
				"payment_gateway": "_Test Gateway",
				"reference_doctype": "Sales Order",
				"reference_name": order.name,
				"company": order.company,
				"grand_total": order.grand_total,
				"currency": order.currency,
				"party_type": "Customer",
				"party": order.customer,
				"email_to": "buyer@example.com",
			}
		)
		request.insert(ignore_permissions=True)
		request.submit()
		return request

	def test_a_request_without_a_gateway_is_sent_by_its_button_only(self):
		invoice = create_sales_invoice(qty=1, rate=1000)
		request = make_payment_request(dt="Sales Invoice", dn=invoice.name, return_doc=1)
		request.update({"payment_gateway_account": None, "payment_gateway": None, "payment_account": None})
		request.save()
		request.submit()
		self.assertEqual(request.status, "Requested")
		self.sent.assert_not_called()

	def test_a_request_with_a_gateway_still_leaves_by_itself(self):
		invoice = create_sales_invoice(qty=1, rate=1000)
		make_payment_request(
			dt="Sales Invoice",
			dn=invoice.name,
			submit_doc=1,
			return_doc=1,
			payment_gateway_account="_Test Gateway - INR - _TC",
		)
		self.sent.assert_called_once()

	def test_the_paid_order_of_a_shop_is_not_asked_for_again_and_is_billed(self):
		order = make_shopping_cart_order("_Test Customer")
		request = self.request_of_a_shop(order)
		self.sent.assert_not_called()
		self.opened.assert_not_called()

		request.run_method("on_payment_authorized", "Completed")
		self.assertEqual(frappe.db.get_value("Payment Request", request.name, "status"), "Paid")
		self.assertTrue(frappe.db.exists("Sales Invoice Item", {"sales_order": order.name, "docstatus": 1}))
