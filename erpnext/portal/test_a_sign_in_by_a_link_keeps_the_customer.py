# //// Neoffice — added file (no upstream equivalent). A link signs a person in with a GET, and Frappe rolls back what a GET
# //// wrote: their customer was attached to them, then forgotten, at every such sign-in (portal/utils.py,
# //// keep_party_of_a_sign_in_link).
"""A buyer who comes in by a link has their customer on the next page.

Played through Frappe's own link, by a real request on a connection of its own: these tests commit, and take away what they
made. That a person the merchant took off does not come back by it is played in neoffice_theme, which writes who was.
"""

from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.auth import LoginManager
from frappe.integrations.doctype.webhook import _add_webhook_to_queue
from frappe.tests.test_api import make_request
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_test_client
from frappe.www.login import _generate_temporary_login_link

from erpnext.selling.doctype.customer.customer import Customer

BUYER = "zz-sign-in-link-buyer@example.com"
NEWCOMER = "zz-sign-in-link-newcomer@example.com"
OFFICE = "ZZ Sign In Link Company"
REFUSALS = "Party of a sign-in by a link not kept"


def customers_named_after(email):
	return frappe.get_all("Customer", filters={"customer_name": f"Lou {email.split('@')[0]}"}, pluck="name")


def open_the_link(path):
	answer = get_test_client().get(path)
	if answer.status_code >= 400:
		# Frappe 15 leaves the transaction of a GET that failed to the end of its connection, which the server closes
		frappe.db.close()
	return answer


def purge():
	frappe.set_user("Administrator")
	for email in (BUYER, NEWCOMER):
		contacts = frappe.get_all("Contact Email", filters={"email_id": email}, pluck="parent")
		links = {"parenttype": "Contact", "parent": ("in", contacts or [""]), "link_doctype": "Customer"}
		customers = frappe.get_all("Dynamic Link", filters=links, pluck="link_name")
		customers += frappe.get_all("Portal User", filters={"user": email}, pluck="parent")
		customers += customers_named_after(email)
		for customer in set(customers):
			frappe.db.set_value("Customer", customer, "customer_primary_contact", None)
		for contact in set(contacts):
			frappe.delete_doc("Contact", contact, force=True, ignore_permissions=True)
		for customer in set(customers):
			frappe.delete_doc("Customer", customer, force=True, ignore_permissions=True)
		if frappe.db.exists("User", email):
			frappe.delete_doc("User", email, force=True, ignore_permissions=True)
		frappe.db.delete("Activity Log", {"user": email})
	frappe.db.commit()  # nosemgrep: the request read what the tests committed


class TestASignInByALink(FrappeTestCase):
	def setUp(self):
		super().setUp()
		purge()
		self.addCleanup(purge)
		role = frappe.db.get_single_value("Portal Settings", "default_role")
		self.addCleanup(frappe.db.set_single_value, "Portal Settings", "default_role", role)
		frappe.db.set_single_value("Portal Settings", "default_role", "Customer")
		for email in (BUYER, NEWCOMER):
			self.an_account(email)
		self.customer = self.the_office_writes_the_buyer_on_a_contact()
		frappe.db.commit()  # nosemgrep: the request has a connection of its own

	def an_account(self, email):
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Lou",
				"last_name": email.split("@")[0],
				"user_type": "Website User",
				"send_welcome_email": 0,
			}
		)
		user.append("roles", {"role": "Customer"})
		user.insert(ignore_permissions=True)

	def the_office_writes_the_buyer_on_a_contact(self):
		customer = frappe.get_doc(
			{"doctype": "Customer", "customer_name": OFFICE, "customer_type": "Company"}
		)
		customer.flags.ignore_mandatory = True
		customer.insert(ignore_permissions=True)
		contact = frappe.get_doc({"doctype": "Contact", "first_name": "Lou"})
		contact.append("email_ids", {"email_id": BUYER, "is_primary": 1})
		contact.append("links", {"link_doctype": "Customer", "link_name": customer.name})
		contact.insert(ignore_permissions=True)
		# An application of the site may open the portal by itself when the office writes the contact
		frappe.db.delete("Portal User", {"user": ("in", (BUYER, NEWCOMER))})
		return customer.name

	def sign_in_by_a_link(self, email, status=302):
		frappe.cache.delete_keys("rl:frappe.www.login.login_via_key")
		link = _generate_temporary_login_link(email, 10)
		answer = make_request(target=open_the_link, args=(link[link.index("/api/") :],))
		frappe.db.rollback()  # reads what the request has left
		self.assertEqual(answer.status_code, status, answer.get_data(as_text=True)[:500])
		if status == 302:
			sessions = frappe.db.sql("select user from `tabSessions` where user = %s", email)
			self.assertTrue(sessions, "the link signed nobody in")

	def customers_of(self, email):
		return frappe.get_all(
			"Portal User", filters={"user": email, "parenttype": "Customer"}, pluck="parent"
		)

	def test_the_customer_their_contact_names_is_theirs_on_the_next_page(self):
		self.sign_in_by_a_link(BUYER)
		self.assertEqual(self.customers_of(BUYER), [self.customer])
		self.sign_in_by_a_link(BUYER)
		self.assertEqual(self.customers_of(BUYER), [self.customer], "a second sign-in adds nothing")

	def test_the_customer_made_at_the_first_sign_in_is_theirs_on_the_next_page(self):
		self.sign_in_by_a_link(NEWCOMER)
		made = customers_named_after(NEWCOMER)
		self.assertEqual(len(made), 1)
		self.assertEqual(self.customers_of(NEWCOMER), made)
		contacts = frappe.get_all("Contact Email", filters={"email_id": NEWCOMER}, pluck="parent")
		self.assertEqual(len(contacts), 1, "the contact of the customer made for them")
		self.sign_in_by_a_link(NEWCOMER)
		self.assertEqual(
			customers_named_after(NEWCOMER), made, "one customer, found again at the next sign-in"
		)
		self.assertEqual(self.customers_of(NEWCOMER), made)

	def test_a_customer_half_made_is_not_kept(self):
		"""Without its contact it would be found by nobody, and each sign-in would make another."""
		with patch(
			"erpnext.portal.utils.create_party_contact", side_effect=frappe.ValidationError("ZZ no contact")
		):
			self.sign_in_by_a_link(NEWCOMER)
		self.assertEqual(customers_named_after(NEWCOMER), [])

	def test_a_customer_whose_insert_fails_is_not_kept(self):
		"""The insert fails once the row is written, and `create_customer_or_supplier` swallows it."""
		on_update = Customer.on_update

		def fail_after_the_request(customer):
			on_update(customer)
			if frappe.flags.party_attached_alone:
				frappe.throw("ZZ the insert fails")

		with patch.object(Customer, "on_update", fail_after_the_request):
			self.sign_in_by_a_link(NEWCOMER)
		self.assertEqual(customers_named_after(NEWCOMER), [])

	def test_a_required_field_the_office_left_empty_does_not_keep_them_out(self):
		frappe.db.set_value("Customer", self.customer, "customer_type", None)
		frappe.db.commit()  # nosemgrep: the request has a connection of its own
		self.sign_in_by_a_link(BUYER)
		self.assertEqual(self.customers_of(BUYER), [self.customer])

	def test_a_sign_in_refused_after_all_leaves_no_customer(self):
		"""An application may turn a person away once their session is made: a shop for professionals only."""
		set_user_info = LoginManager.set_user_info
		made = []

		def refuse_the_newcomer(login, *args, **kwargs):
			"""Called a first time for the visitor who opens the link, whom nobody refuses."""
			if login.user != NEWCOMER:
				return set_user_info(login, *args, **kwargs)
			made.extend(customers_named_after(NEWCOMER))
			raise frappe.PermissionError("ZZ not here")

		with patch.object(LoginManager, "set_user_info", refuse_the_newcomer):
			self.sign_in_by_a_link(NEWCOMER, status=403)
		self.assertEqual(len(made), 1, "refused once the request had made their customer")
		self.assertEqual(customers_named_after(NEWCOMER), [])

	def test_what_the_rest_of_the_sign_in_wrote_is_rolled_back_as_before(self):
		"""Frappe writes « logged in » in the same request, before the customer is looked for."""
		self.sign_in_by_a_link(BUYER)
		self.assertEqual(self.customers_of(BUYER), [self.customer])
		self.assertFalse(frappe.db.exists("Activity Log", {"user": BUYER, "operation": "Login"}))

	def test_a_webhook_on_their_customer_is_sent(self):
		"""The one the request asked for was rolled back with it."""
		sent = []

		def ask_for_a_webhook(customer, alone):
			_add_webhook_to_queue("after the request" if alone else "in the request", customer)

		def send():
			sent.extend(row.webhook for row in frappe.local._webhook_queue)

		webhooks = "frappe.integrations.doctype.webhook.flush_webhook_execution_queue"
		with patch(webhooks, send), self.after_each_save_of_the_customer(ask_for_a_webhook):
			self.sign_in_by_a_link(BUYER)
		self.assertEqual(set(sent), {"after the request"})

	@contextmanager
	def after_each_save_of_the_customer(self, act):
		"""`act(customer, alone)` once the buyer's sign-in has saved it; `alone`: after the rollback of the request.

		How many saves the request itself makes is not ours to say: an application may look for the customer again (webshop).
		After the save, and not in it: an application may write the row by itself there."""
		save, saves = Customer.save, []

		def save_then_act(customer, *args, **kwargs):
			saved = save(customer, *args, **kwargs)
			if frappe.session.user == BUYER:
				saves.append(bool(frappe.flags.party_attached_alone))
				act(customer, saves[-1])
			return saved

		with patch.object(Customer, "save", save_then_act):
			yield saves

	def refuse_the_buyer(self, customer):
		frappe.db.delete("Portal User", {"parent": customer.name, "user": BUYER})

	def modified(self):
		return frappe.db.get_value("Customer", self.customer, "modified")

	def test_a_row_the_save_refuses_is_not_asked_for_again(self):
		def refuse(customer, alone):
			self.refuse_the_buyer(customer)

		before = self.modified()
		with self.after_each_save_of_the_customer(refuse) as saves:
			self.sign_in_by_a_link(BUYER)
		self.assertEqual(self.customers_of(BUYER), [])
		self.assertTrue(saves)
		self.assertFalse(any(saves), "looked for in the request Frappe rolls back, and no more")
		self.assertEqual(self.modified(), before)

	def test_a_row_refused_meanwhile_is_refused(self):
		"""The merchant takes them off between the request and what is written after it."""

		def refuse_from_now_on(customer, alone):
			if alone:
				self.refuse_the_buyer(customer)

		before = self.modified()
		with self.after_each_save_of_the_customer(refuse_from_now_on) as saves:
			self.sign_in_by_a_link(BUYER)
		self.assertIn(True, saves)
		self.assertEqual(self.customers_of(BUYER), [])
		self.assertEqual(
			self.modified(), before, "nor is the customer saved in the name of the person refused"
		)

	def test_a_customer_that_cannot_be_saved_then_lets_the_person_in(self):
		def fail_from_now_on(customer, alone):
			if alone:
				frappe.throw("ZZ the second save fails")

		self.addCleanup(self.forget_the_refusals)
		self.forget_the_refusals()
		before = self.modified()
		with self.after_each_save_of_the_customer(fail_from_now_on) as saves:
			self.sign_in_by_a_link(BUYER)
		self.assertEqual(saves.count(True), 1, "tried once, not again and again")
		self.assertEqual((self.customers_of(BUYER), self.modified()), ([], before))
		logged = frappe.get_all("Error Log", filters={"method": REFUSALS}, pluck="error")
		self.assertEqual(len(logged), 1)
		self.assertIn("ZZ the second save fails", logged[0])

	def forget_the_refusals(self):
		frappe.db.delete("Error Log", {"method": REFUSALS})
		frappe.db.commit()  # nosemgrep: the request writes there, and would wait for us
