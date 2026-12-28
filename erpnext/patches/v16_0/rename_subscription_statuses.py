# //// Neoffice — added file (no upstream equivalent)
"""ERPNext 16 calls two states of a subscription by another name, and converts no row: « Trialling » is « Trialing », « Past Due Date » is
« Grace Period ». A subscription that came from ERPNext 15 in one of them is refused at each save, the nightly pass included: it fails
every night, and the invoice of its next period is rolled back with it. To remove once upstream renames the rows itself."""

import frappe

RENAMED = {"Trialling": "Trialing", "Past Due Date": "Grace Period"}


def execute():
	subscription = frappe.qb.DocType("Subscription")
	for old, new in RENAMED.items():
		frappe.qb.update(subscription).set(subscription.status, new).where(subscription.status == old).run()
