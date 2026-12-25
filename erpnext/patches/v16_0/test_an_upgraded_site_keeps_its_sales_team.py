# //// Neoffice — added file (no upstream equivalent)
"""A site that comes from ERPNext 15 keeps the sales team, the commission and the source of a sale on its forms."""

import frappe
from frappe.tests import IntegrationTestCase

# //// Neoffice — the module, not its `execute`: a file of patches/ that holds an `execute` is taken for a patch missing in patches.txt
from erpnext.patches.v16_0 import apply_selling_settings_section_toggles as the_patch
from erpnext.selling.doctype.selling_settings.selling_settings import COMMISSION_SECTIONS, UTM_DOCTYPES


class TestAnUpgradedSiteKeepsItsSalesTeam(IntegrationTestCase):
	def test_the_sections_stay_on_the_forms(self):
		doctypes = set(COMMISSION_SECTIONS) | set(UTM_DOCTYPES)
		sections = [(d, s) for d, of_d in COMMISSION_SECTIONS.items() for s in of_d]
		sections += [(d, "utm_analytics_section") for d in UTM_DOCTYPES]
		for doctype, section in sections:
			frappe.db.delete(
				"Property Setter", {"doc_type": doctype, "field_name": section, "property": "hidden"}
			)

		the_patch.execute()  # //// Neoffice — see the import

		for doctype in doctypes:
			frappe.clear_cache(doctype=doctype)
		hidden = [
			f"{d}.{s}"
			for d, s in sections
			if frappe.get_meta(d).has_field(s) and frappe.get_meta(d).get_field(s).hidden
		]
		self.assertEqual(hidden, [])
