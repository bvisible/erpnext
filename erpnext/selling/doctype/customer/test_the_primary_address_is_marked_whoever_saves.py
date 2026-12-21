# //// Neoffice — added file (no upstream equivalent)
# Copyright (c) 2026, Neoffice and contributors
# License: GNU General Public License v3. See license.txt

import frappe

from erpnext.tests.utils import ERPNextTestSuite


class TestThePrimaryAddressIsMarkedWhoeverSaves(ERPNextTestSuite):
	def test_a_person_without_rights_on_addresses_saves_the_customer(self):
		customer = frappe.get_doc(
			{"doctype": "Customer", "customer_name": "_Test Primary Mark", "customer_type": "Company"}
		).insert()
		address = frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": "_Test Primary Mark",
				"address_type": "Billing",
				"address_line1": "Test Street 1",
				"city": "Test City",
				"country": frappe.db.get_value("Country", {}, "name"),
				"links": [{"link_doctype": "Customer", "link_name": customer.name}],
			}
		).insert()
		frappe.db.set_value("Address", address.name, "is_primary_address", 0)
		customer.reload()
		customer.customer_primary_address = address.name

		with self.set_user("Guest"):
			self.assertFalse(frappe.has_permission("Address", "write", address.name))
			customer.save(ignore_permissions=True)

		self.assertEqual(frappe.db.get_value("Address", address.name, "is_primary_address"), 1)
