# //// Neoffice — added file (no upstream equivalent). neoffice-maintenance#3150: a User Permission on a
# //// Customer or a Supplier bounds Link fields only. A party carried by a Dynamic Link (a quotation, an
# //// opportunity, a payment, a subscription, the links of a contact or an address) was not bounded: a
# //// seller limited to some customers read and created the documents of all the others. The two hooks
# //// below add that bound. A user with no such User Permission gets no condition and no verdict.
import frappe
from frappe.core.doctype.user_permission.user_permission import get_user_permissions

PARTY_TYPES = ("Customer", "Supplier")

# doctype -> (the field naming the party's doctype, the field naming the party)
PARTY_FIELDS = {
	"Quotation": ("quotation_to", "party_name"),
	"Opportunity": ("opportunity_from", "party_name"),
	"Subscription": ("party_type", "party"),
	"Payment Entry": ("party_type", "party"),
}
LINKED = ("Contact", "Address")


def _bounds(user, doctype):
	"""{party type: names allowed}, only for the party types a User Permission limits on `doctype`."""
	permissions = get_user_permissions(user or frappe.session.user)
	bounds = {}
	for party_type in PARTY_TYPES:
		names = [
			p.get("doc")
			for p in permissions.get(party_type, [])
			if not p.get("applicable_for") or p.get("applicable_for") == doctype
		]
		if names:
			bounds[party_type] = names
	return bounds


def _in(names):
	return ", ".join(frappe.db.escape(name) for name in names)


def get_permission_query_conditions(user=None, doctype=None):
	bounds = _bounds(user, doctype)
	if not bounds:
		return ""

	if doctype in PARTY_FIELDS:
		type_field, name_field = PARTY_FIELDS[doctype]
		return " and ".join(
			f"(ifnull(`tab{doctype}`.`{type_field}`, '') != {frappe.db.escape(party_type)}"
			f" or ifnull(`tab{doctype}`.`{name_field}`, '') in ('', {_in(names)}))"
			for party_type, names in bounds.items()
		)

	if doctype not in LINKED:
		return ""
	# A contact or an address stays visible when one of its parties is allowed, or when it names none of a limited type.
	links = (
		"select 1 from `tabDynamic Link` dl"
		f" where dl.parenttype = {frappe.db.escape(doctype)} and dl.parent = `tab{doctype}`.`name`"
	)
	limited = f"{links} and dl.link_doctype in ({_in(bounds)})"
	allowed = " or ".join(
		f"(dl.link_doctype = {frappe.db.escape(party_type)} and dl.link_name in ({_in(names)}))"
		for party_type, names in bounds.items()
	)
	return f"(not exists ({limited}) or exists ({links} and ({allowed})))"


def _no_objection():
	"""What this hook answers when it has nothing against the act. Frappe 15 asks the next hook on None and ends the reading
	on any other value; Frappe 16 takes every falsy answer for a refusal, None included, and asks the next hook on True: a
	None there refused the payments, quotations, contacts and addresses to every account but Administrator."""
	return True if int(str(frappe.__version__).split(".")[0]) >= 16 else None


def has_permission(doc, ptype=None, user=None, debug=False):
	"""False refuses; `_no_objection()` leaves the decision to the other rules."""
	bounds = _bounds(user, doc.doctype)
	if not bounds:
		return _no_objection()

	if doc.doctype in PARTY_FIELDS:
		type_field, name_field = PARTY_FIELDS[doc.doctype]
		allowed = bounds.get(doc.get(type_field))
		party = doc.get(name_field)
		return False if allowed is not None and party and party not in allowed else _no_objection()

	if doc.doctype not in LINKED:
		return _no_objection()
	links = [row for row in doc.get("links") or [] if row.link_doctype in bounds and row.link_name]
	if links and not any(row.link_name in bounds[row.link_doctype] for row in links):
		return False
	return _no_objection()
