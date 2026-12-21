# //// Neoffice — added file (no upstream equivalent). neoffice-maintenance#3150: a seller limited to one
# //// customer by a User Permission neither reads nor creates what belongs to another one through a Dynamic Link.
import frappe
from frappe.permissions import add_user_permission
from frappe.tests.utils import FrappeTestCase

SELLER = "test_party_bound_seller@example.com"
FREE = "test_party_free_seller@example.com"
MINE = "_Test Bound Customer"
THEIRS = "_Test Other Customer"


class TestPartyUserPermissions(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for email in (SELLER, FREE):
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					doctype="User", email=email, first_name="Party bound", send_welcome_email=0
				).insert(ignore_permissions=True)
			frappe.get_doc("User", email).add_roles("Sales User", "Sales Master Manager", "Accounts User")
		for name in (MINE, THEIRS):
			if not frappe.db.exists("Customer", name):
				frappe.get_doc(doctype="Customer", customer_name=name, customer_type="Company").insert(
					ignore_permissions=True, ignore_mandatory=True
				)
		add_user_permission("Customer", MINE, SELLER, ignore_permissions=True)

		cls.contacts, cls.addresses, cls.quotations = {}, {}, {}
		for name in (MINE, THEIRS):
			cls.contacts[name] = cls._insert(
				doctype="Contact",
				first_name=f"{name} contact",
				links=[{"link_doctype": "Customer", "link_name": name}],
			)
			cls.addresses[name] = cls._insert(
				doctype="Address",
				address_title=f"{name} address",
				address_line1="1 Test Street",
				city="Sion",
				country="Switzerland",
				links=[{"link_doctype": "Customer", "link_name": name}],
			)
			cls.quotations[name] = cls._insert(doctype="Quotation", quotation_to="Customer", party_name=name)
		cls.orphan = cls._insert(doctype="Contact", first_name="_Test Contact of nobody")

	@staticmethod
	def _insert(**values):
		doc = frappe.get_doc(values)
		doc.flags.ignore_mandatory = True
		doc.flags.ignore_validate = True
		return doc.insert(ignore_permissions=True, ignore_links=True).name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _seen(self, user, doctype, names):
		frappe.set_user(user)
		return set(frappe.get_list(doctype, filters={"name": ["in", list(names)]}, pluck="name"))

	def test_the_lists_hold_the_allowed_customer_only(self):
		for doctype, made in (
			("Contact", self.contacts),
			("Address", self.addresses),
			("Quotation", self.quotations),
		):
			with self.subTest(doctype):
				self.assertEqual(self._seen(SELLER, doctype, made.values()), {made[MINE]})

	def test_a_document_of_another_customer_cannot_be_opened(self):
		for doctype, made in (
			("Contact", self.contacts),
			("Address", self.addresses),
			("Quotation", self.quotations),
		):
			with self.subTest(doctype):
				self.assertTrue(frappe.has_permission(doctype, "read", made[MINE], user=SELLER))
				self.assertFalse(frappe.has_permission(doctype, "read", made[THEIRS], user=SELLER))

	def test_nothing_can_be_made_for_another_customer(self):
		for values in (
			{"doctype": "Quotation", "quotation_to": "Customer"},
			{"doctype": "Opportunity", "opportunity_from": "Customer"},
			{"doctype": "Payment Entry", "party_type": "Customer"},
		):
			field = "party" if values["doctype"] == "Payment Entry" else "party_name"
			with self.subTest(values["doctype"]):
				theirs = frappe.get_doc({**values, field: THEIRS})
				mine = frappe.get_doc({**values, field: MINE})
				self.assertFalse(frappe.has_permission(values["doctype"], "create", theirs, user=SELLER))
				self.assertTrue(frappe.has_permission(values["doctype"], "create", mine, user=SELLER))

	def test_a_contact_of_nobody_stays_visible(self):
		self.assertEqual(self._seen(SELLER, "Contact", [self.orphan]), {self.orphan})

	def test_a_user_without_user_permission_sees_what_they_saw(self):
		for doctype, made in (
			("Contact", self.contacts),
			("Address", self.addresses),
			("Quotation", self.quotations),
		):
			with self.subTest(doctype):
				self.assertEqual(self._seen(FREE, doctype, made.values()), set(made.values()))
