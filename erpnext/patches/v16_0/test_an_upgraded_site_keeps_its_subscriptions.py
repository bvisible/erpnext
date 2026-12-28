# //// Neoffice — added file (no upstream equivalent)
"""A subscription that comes from ERPNext 15 in a state ERPNext 16 renamed is still processed at night."""

import frappe
from frappe.utils import add_months, nowdate

from erpnext.accounts.doctype.subscription.test_subscription import (
	create_parties,
	create_subscription,
	make_plans,
	reset_settings,
)

# //// Neoffice — the module, not its `execute`: a file of patches/ that holds an `execute` is taken for a patch missing in patches.txt
from erpnext.patches.v16_0 import rename_subscription_statuses as the_patch
from erpnext.tests.utils import ERPNextTestSuite


class TestAnUpgradedSiteKeepsItsSubscriptions(ERPNextTestSuite):
	def setUp(self):
		make_plans()
		create_parties()
		reset_settings()

	def carried_from_15(self, status, **kwargs):
		name = create_subscription(start_date=nowdate(), **kwargs).name
		frappe.db.set_value("Subscription", name, "status", status, update_modified=False)
		return name

	def test_a_renamed_state_is_refused_until_the_patch_has_run(self):
		for old in the_patch.RENAMED:
			with self.subTest(old):
				name = self.carried_from_15(old)
				self.assertRaises(frappe.ValidationError, frappe.get_doc("Subscription", name).save)

				the_patch.execute()

				self.assertEqual(frappe.db.get_value("Subscription", name, "status"), the_patch.RENAMED[old])
				frappe.get_doc("Subscription", name).save()

	def test_every_state_the_patch_writes_is_one_of_the_form(self):
		known = frappe.get_meta("Subscription").get_field("status").options.split("\n")
		self.assertEqual([new for new in the_patch.RENAMED.values() if new not in known], [])
		self.assertEqual([old for old in the_patch.RENAMED if old in known], [])

	def test_the_other_states_do_not_move(self):
		names = {status: self.carried_from_15(status) for status in ("Active", "Unpaid", "Cancelled")}

		the_patch.execute()

		for status, name in names.items():
			self.assertEqual(frappe.db.get_value("Subscription", name, "status"), status)

	def test_the_nightly_pass_bills_a_carried_subscription_again(self):
		name = self.carried_from_15("Past Due Date")
		the_patch.execute()

		subscription = frappe.get_doc("Subscription", name)
		subscription.process(add_months(nowdate(), 1))

		self.assertTrue(frappe.db.exists("Sales Invoice", {"subscription": name}))
