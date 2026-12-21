import frappe


def execute():
	for ws in ["Receivables", "Payables"]:
		frappe.delete_doc_if_exists("Workspace Sidebar", ws)
		# //// Neoffice — upstream deletes both workspaces as well. Our fork ships them, and they are two of the spaces a person is
		# //// given (Neoffice's access model): deleted, « Payables » took the access rows of everyone who held it away, and the
		# //// suppliers were no longer a document of the accountant.
		# frappe.delete_doc_if_exists("Workspace", ws)
