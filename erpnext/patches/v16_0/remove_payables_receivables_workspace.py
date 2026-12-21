import frappe


def execute():
	for ws in ["Receivables", "Payables"]:
		frappe.delete_doc_if_exists("Workspace Sidebar", ws)
		# //// Neoffice — upstream deletes both workspaces. Our fork still ships "Receivables", with its number cards
		# //// and charts, and Neoffice reads it: deleting it here would drop it right after the sync imported it.
		if ws != "Receivables":
			frappe.delete_doc_if_exists("Workspace", ws)
