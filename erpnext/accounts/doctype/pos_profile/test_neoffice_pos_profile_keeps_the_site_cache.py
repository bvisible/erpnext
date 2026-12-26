# //// Neoffice — added file (no upstream equivalent). ERPNext empties the cache of the whole site each time a till (POS Profile) is
# //// saved or deleted, to write again who opens on a till. Ours forgets the users whose mark changes, and nobody else.
import frappe
from frappe.tests.utils import FrappeTestCase

KEPT = "neoffice_test_kept_by_the_site"
TILL = "_Test Till Cache"
CASHIERS = ("test_till_cache_one@example.com", "test_till_cache_two@example.com")


def a_till():
	"""A till of the test's own on a company of the site, paid in cash."""
	company = frappe.db.get_value("Company", {"is_group": 0}, "name", order_by="creation")

	def of_the_company(doctype, **filters):
		return frappe.db.get_value(doctype, {"company": company, "is_group": 0, **filters}, "name")

	cash = frappe.get_doc(
		doctype="Mode of Payment",
		mode_of_payment="_Test Till Cache Cash",
		type="Cash",
		enabled=1,
		accounts=[{"company": company, "default_account": of_the_company("Account", account_type="Cash")}],
	).insert()
	return frappe.get_doc(
		doctype="POS Profile",
		name=TILL,
		company=company,
		currency=frappe.get_cached_value("Company", company, "default_currency"),
		warehouse=of_the_company("Warehouse"),
		cost_center=of_the_company("Cost Center"),
		write_off_account=of_the_company("Account", root_type="Expense"),
		write_off_cost_center=of_the_company("Cost Center"),
		write_off_limit=1,
		payments=[{"mode_of_payment": cash.name, "default": 1}],
	).insert()


class TestNeofficePOSProfileKeepsTheSiteCache(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.db.delete("POS Profile User")
		for email in CASHIERS:
			if not frappe.db.exists("User", email):
				frappe.get_doc(doctype="User", email=email, first_name="Till", send_welcome_email=0).insert()
			# What a run undone in the database left in the cache, and what this one leaves
			frappe.cache.hdel("defaults", email)
			cls.addClassCleanup(frappe.cache.hdel, "defaults", email)
		cls.till = a_till()

	def setUp(self):
		frappe.cache.set_value(KEPT, "here")
		self.addCleanup(frappe.cache.delete_value, KEPT)

	def is_kept(self):
		# What the other processes read, not the copy of this one
		frappe.local.cache.pop(frappe.cache.make_key(KEPT), None)
		return frappe.cache.get_value(KEPT) == "here"

	def opened_by(self, *emails):
		self.till.reload()
		self.till.set("applicable_for_users", [{"user": email, "default": 1} for email in emails])
		self.till.save()

	def marked(self):
		return {email for email in CASHIERS if frappe.defaults.get_user_default("is_pos", email)}

	def test_a_till_saved_leaves_the_cache_of_the_site(self):
		self.till.reload()
		self.till.save()
		self.assertTrue(self.is_kept(), "a till saved emptied the cache of the whole site")

	def test_a_till_made_then_deleted_leaves_the_cache_of_the_site(self):
		other = frappe.copy_doc(self.till)
		other.name = f"{TILL} Two"
		other.insert()
		self.assertTrue(self.is_kept(), "a till made emptied the cache of the whole site")
		frappe.delete_doc("POS Profile", other.name)
		self.assertTrue(self.is_kept(), "a till deleted emptied the cache of the whole site")

	def test_the_mark_follows_the_users_of_the_tills(self):
		first, second = CASHIERS
		self.opened_by(first)
		self.assertEqual(self.marked(), {first})

		self.opened_by(first, second)
		self.assertEqual(self.marked(), {first, second})

		for email in CASHIERS:
			frappe.cache.hset("bootinfo", email, {"user": "as it was"})
			self.addCleanup(frappe.cache.hdel, "bootinfo", email)
		self.opened_by(second)
		self.assertEqual(self.marked(), {second})
		self.assertIsNone(frappe.cache.hget("bootinfo", first), "the desk's boot carries the mark")
		self.assertIsNotNone(frappe.cache.hget("bootinfo", second), "nothing changed for this one")
		self.assertTrue(self.is_kept(), "a change of cashiers emptied the cache of the whole site")
