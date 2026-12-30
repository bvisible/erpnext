# //// Neoffice — added file (no upstream equivalent): the customer display of the till (www/pos-viewer) opens. Its style
# //// sheet is included by Jinja, which reads its comments too: a tag written in one of them made the page a 500 for ten
# //// weeks (20.10 to 30.12.2026), and nothing said so before failed pages went to the error log.
import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.serve import get_response


class TestNeofficeTheCustomerDisplayOpens(IntegrationTestCase):
	def test_a_visitor_opens_it_with_its_styles(self):
		self.addCleanup(lambda: hasattr(frappe.local, "request") and delattr(frappe.local, "request"))
		with self.set_user("Guest"):
			set_request(method="GET", path="/pos-viewer")
			response = get_response("pos-viewer")
		self.assertEqual(response.status_code, 200)
		page = response.get_data(as_text=True)
		self.assertIn('id="auth-modal"', page)
		self.assertIn(".pos-viewer-container {", page)
