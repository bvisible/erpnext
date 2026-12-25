# //// Neoffice — added file (no upstream equivalent). ERPNext empties the cache of the whole site each time an Employee
# //// record is saved, so that who sees whom follows a change of the hierarchy. Ours forgets that alone, and only then.
import frappe
from frappe.core.doctype.user_permission.user_permission import get_user_permissions
from frappe.tests.utils import FrappeTestCase

KEPT = "neoffice_test_kept_by_the_site"
CHIEF = "test_employee_cache_chief@example.com"


class TestNeofficeEmployeeKeepsTheSiteCache(FrappeTestCase):
	def setUp(self):
		frappe.cache.set_value(KEPT, "here")
		self.addCleanup(frappe.cache.delete_value, KEPT)

	def employee(self, first_name, **values):
		return frappe.get_doc(
			doctype="Employee",
			first_name=first_name,
			company=frappe.get_all("Company", limit=1, pluck="name")[0],
			gender=frappe.get_all("Gender", limit=1, pluck="name")[0],
			date_of_birth="1990-05-08",
			date_of_joining="2020-01-01",
			status="Active",
			**values,
		).insert()

	def is_kept(self):
		# What the other processes read, not the copy of this one
		frappe.local.cache.pop(frappe.cache.make_key(KEPT), None)
		return frappe.cache.get_value(KEPT) == "here"

	def test_a_record_made_or_corrected_leaves_the_cache_of_the_site(self):
		one = self.employee("_Test Cache One")
		self.assertTrue(self.is_kept(), "a new record emptied the cache of the whole site")
		one.reload()
		one.cell_number = "+41790000000"
		one.save()
		self.assertTrue(self.is_kept(), "a phone number corrected emptied the cache of the whole site")

	def test_who_sees_whom_follows_the_hierarchy(self):
		boss = self.employee("_Test Cache Boss")
		if not frappe.db.exists("User", CHIEF):
			frappe.get_doc(doctype="User", email=CHIEF, first_name="Chief", send_welcome_email=0).insert()
		frappe.get_doc(
			doctype="User Permission",
			user=CHIEF,
			allow="Employee",
			for_value=boss.name,
			apply_to_all_doctypes=1,
		).insert()

		def seen():
			return {row.doc for row in get_user_permissions(CHIEF)["Employee"]}

		self.assertEqual(seen(), {boss.name})

		member = self.employee("_Test Cache Member", reports_to=boss.name)
		self.assertEqual(seen(), {boss.name, member.name})

		frappe.cache.set_value(KEPT, "here")
		frappe.cache.hset("bootinfo", CHIEF, {"user": "as it was"})
		member.reload()
		member.reports_to = None
		member.save()
		self.assertEqual(seen(), {boss.name})
		self.assertIsNone(frappe.cache.hget("bootinfo", CHIEF), "the desk's boot carries the permissions")
		self.assertTrue(self.is_kept(), "a change of the hierarchy emptied the cache of the whole site")
