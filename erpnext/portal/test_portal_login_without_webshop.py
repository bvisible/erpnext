# //// Neoffice — added file (no upstream equivalent). A site without the webshop app has no Webshop Settings:
# //// the portal login hook (create_customer_or_supplier) must still make a new Website User a Customer.

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.portal.utils import create_customer_or_supplier

EMAIL = "no-webshop-portal@example.com"
SETTINGS = "Webshop Settings"


def purge(email: str) -> None:
	"""Everything the login of ``email`` may have made, the hook can commit."""
	frappe.set_user("Administrator")
	for link in frappe.get_all("Portal User", filters={"user": email}, fields=["parent", "parenttype"]):
		if frappe.db.exists(link.parenttype, link.parent):
			frappe.delete_doc(link.parenttype, link.parent, force=True, ignore_permissions=True)
	for row in frappe.get_all("Contact Email", filters={"email_id": email}, fields=["parent"]):
		if frappe.db.exists("Contact", row.parent):
			frappe.delete_doc("Contact", row.parent, force=True, ignore_permissions=True)
	if frappe.db.exists("User", email):
		frappe.delete_doc("User", email, force=True, ignore_permissions=True)


class TestPortalLoginWithoutWebshop(FrappeTestCase):
	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(purge, EMAIL)
		self.addCleanup(
			frappe.db.set_single_value,
			"Portal Settings",
			"default_role",
			frappe.db.get_single_value("Portal Settings", "default_role"),
		)
		purge(EMAIL)
		frappe.db.set_single_value("Portal Settings", "default_role", "Customer")
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": EMAIL,
				"first_name": "No Webshop",
				"user_type": "Website User",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
		user.add_roles("Customer")

	def test_the_first_login_makes_a_customer_where_the_site_has_no_webshop_settings(self):
		exists, get_single = frappe.db.exists, frappe.get_single

		def without_the_doctype(doctype, name=None, *args, **kwargs):
			if doctype == "DocType" and name == SETTINGS:
				return None
			return exists(doctype, name, *args, **kwargs)

		def without_the_single(doctype, *args, **kwargs):
			if doctype == SETTINGS:
				raise frappe.DoesNotExistError(f"DocType {SETTINGS} not found")
			return get_single(doctype, *args, **kwargs)

		frappe.set_user(EMAIL)
		with (
			patch.object(frappe.db, "exists", without_the_doctype),
			patch.object(frappe, "get_single", without_the_single),
		):
			party = create_customer_or_supplier()

		self.assertIsNotNone(party, "the login of a new Website User made no Customer")
		self.assertEqual(party.doctype, "Customer")
