# //// Neoffice — added file (no upstream equivalent)
"""Whether a company settles its VAT at the flat rate (« taux de la dette fiscale nette »).

The choice is kept in Neoffice Company Settings, a document of another app of ours (neoffice_wizard). Read without asking
whether that app is there, the invoices of a site that has ERPNext alone could not be submitted: « Table
'tabNeoffice Company Settings' doesn't exist »."""

import frappe

SETTINGS = "Neoffice Company Settings"


def settles_vat_at_the_flat_rate(company):
	if not frappe.db.table_exists(SETTINGS):
		return False
	return frappe.db.get_value(SETTINGS, company, "vat_accounting_method") == "Flat-rate taxation"
