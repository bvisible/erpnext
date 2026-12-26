import sys  # //// Neoffice — for attach_party_alone

import frappe
from frappe.auth import SAFE_HTTP_METHODS  # //// Neoffice — for keep_party_of_a_sign_in_link

# //// Neoffice — import added for the Territory root used when creating a portal Customer below
# //// (28b1f44368, 2025-04-28 "Fix bug create customer").
from frappe.utils.nestedset import get_root_of


def set_default_role(doc, method):
	"""Set customer, supplier, student, guardian based on email"""
	if frappe.flags.setting_role or frappe.flags.in_migrate:
		return

	roles = frappe.get_roles(doc.name)

	contact_name = frappe.get_value("Contact", dict(email_id=doc.email))
	if contact_name:
		contact = frappe.get_doc("Contact", contact_name)
		for link in contact.links:
			frappe.flags.setting_role = True
			if link.link_doctype == "Customer" and "Customer" not in roles:
				doc.add_roles("Customer")
			elif link.link_doctype == "Supplier" and "Supplier" not in roles:
				doc.add_roles("Supplier")

# //// Neoffice ▼▼▼ create_customer_or_supplier is rewritten — +142 / -24 lines against upstream.
####
# //// Upstream: if the session user has no party yet (party_exists), create one, blank, with
# //// ignore_mandatory, then a Contact. On our sites that produced duplicate Customers and
# //// half-filled records: the webshop signs the shopper in through this same on_session_creation
# //// hook, and our Customer has mandatory fields upstream's blank insert never fills
# //// (default_currency is reqd in our customer.json — see selling/doctype/customer/customer.py).
####
# //// What ours does instead (28b1f44368, 2025-04-28 "Fix bug create customer"; d62d07f7d4,
# //// 2025-08-15 "improve customer portal user linking"):
# ////   - looks for an existing party in THREE ways before creating anything — the Portal User
# ////     row, the Contact links, then a Customer with the same full name — and links the user to
# ////     the one it finds (portal_users row) rather than creating a second;
# ////   - fills the new Customer properly: customer_type, Territory root, customer group (from
# ////     Webshop Settings when it defines one) and the company default_currency;
# ////   - honours a `skip_customer_creation` flag on the User, so a caller that creates the
# ////     account itself is not shadowed by this hook;
# ////   - never lets the hook break the login: the insert and the contact creation are wrapped,
# ////     a DuplicateEntryError falls back to linking the existing Customer, and failures are
# ////     logged instead of raised.
####
# //// TO REVIEW before the upstream merge:
# ////   - matching a party by CUSTOMER NAME (full name of the user) merges two different people
# ////     who happen to share a name into one Customer record;
# ////   - the same "already exists" check is written three times over, once after party.update();
# ////   - `except Exception` around the insert turns a real failure into a silent None;
# ////   - it reads the `Webshop Settings` single, which the webshop app owns, not erpnext;
# ////   - upstream's party_exists() is now only used by the (unmarked) callers below.
# //// Resolve this function from the two commits above, not line by line.
# //// Neoffice — added function (no upstream equivalent), see create_customer_or_supplier.
def _non_group_customer_group():
	"""The Customer Group of Selling Settings when it is not a group, else the first one that is not."""
	group = frappe.db.get_single_value("Selling Settings", "customer_group")
	if group and not frappe.db.get_value("Customer Group", group, "is_group"):
		return group
	return frappe.db.get_value("Customer Group", {"is_group": 0}, "name", order_by="creation asc")


# //// Neoffice — added function (no upstream equivalent). A sign-in by a link (e-mail link, signed link, invitation) is a
# //// GET, and Frappe rolls back what a GET wrote: the row that ties a person to their customer, or the customer just made
# //// for them, was lost at every such sign-in, and the shop showed them the public prices. A commit here, or
# //// `frappe.local.flags.commit`, would also validate what every other hook of the sign-in wrote. So their party is looked
# //// for again once the request is rolled back, in a transaction that holds nothing else. A request that commits after
# //// all drops the callback: there is nothing left to do. To remove when Frappe keeps what a sign-in by a link writes.
def keep_party_of_a_sign_in_link(user):
	request = getattr(frappe.local, "request", None)
	if not request or request.method not in SAFE_HTTP_METHODS or frappe.flags.party_attached_alone:
		return
	# Queued again from the queue itself, so behind the callbacks of everybody else: the commit empties it
	frappe.db.after_rollback.add(lambda: frappe.db.after_rollback.add(lambda: attach_party_alone(user)))


# //// Neoffice — added function (no upstream equivalent), see keep_party_of_a_sign_in_link. The whole search is made again, by
# //// the same person and on what the database holds now: whoever may refuse the row refuses it here too. Nothing is kept
# //// unless the row is there at the end: neither the save of a customer that refused them, nor a customer half made.
def attach_party_alone(user):
	# Inside an `except`, the rollback is that of a request that ended on an error (Frappe 16): nobody was let in
	if frappe.session.user != user or sys.exc_info()[0]:
		return
	frappe.flags.party_attached_alone = True
	# The webhooks of the request went with it, but not their list, and Frappe sends none while it holds something
	frappe.local._webhook_queue = []
	try:
		party = create_customer_or_supplier()
		if party and not is_portal_user_of(party, user):
			# Just made: the second look finds its contact and writes the row, as the webshop's own hook does for a POST
			party = create_customer_or_supplier()
		if party and is_portal_user_of(party, user):
			frappe.db.commit()  # nosemgrep: the request is rolled back, nothing but the party is pending
		else:
			frappe.db.rollback()
	except Exception:
		# The person is signed in already, and their next sign-in tries again: nothing here may end their request
		try:
			frappe.db.rollback()
			frappe.log_error("Party of a sign-in by a link not kept", frappe.get_traceback())
			frappe.db.commit()  # nosemgrep: this line of the Error Log, and nothing else
		except Exception:
			frappe.logger().error("Party of a sign-in by a link not kept", exc_info=True)
	finally:
		frappe.flags.party_attached_alone = False


# //// Neoffice — added function (no upstream equivalent): the row that opens a customer, or a supplier, to a portal account.
def is_portal_user_of(party, user):
	return frappe.db.exists("Portal User", {"parenttype": party.doctype, "parent": party.name, "user": user})


def create_customer_or_supplier():
	"""Based on the default Role (Customer, Supplier), create a Customer / Supplier.
	Called on_session_creation hook.
	"""
	user = frappe.session.user

	# //// Neoffice — a User flagged skip_customer_creation is left alone (see the header of this function).
	user_doc = frappe.get_doc("User", user)
	if hasattr(user_doc, "flags") and getattr(user_doc.flags, "skip_customer_creation", False) or user_doc.user_type != "Website User":
		return

	user_roles = frappe.get_roles()
	portal_settings = frappe.get_single("Portal Settings")
	default_role = portal_settings.default_role

	if default_role not in ["Customer", "Supplier"]:
		return

	# create customer / supplier if the user has that role
	if portal_settings.default_role and portal_settings.default_role in user_roles:
		doctype = portal_settings.default_role
	else:
		doctype = None

	if not doctype:
		return

	# //// Check if the customer/supplier already exists
	# First check via Portal User (most reliable)
	existing_portal_user = frappe.db.get_value("Portal User", 
		{"user": user, "parenttype": doctype}, 
		"parent")
	
	if existing_portal_user:
		return frappe.get_doc(doctype, existing_portal_user)
	
	# Then check via Contact
	existing_party = None
	contact_name = frappe.db.get_value("Contact", {"email_id": user})

	if contact_name:
		contact = frappe.get_doc("Contact", contact_name)
		for link in contact.links:
			if link.link_doctype == doctype:
				existing_party = frappe.get_doc(doctype, link.link_name)
				# Link to Portal User if not already linked
				# //// Neoffice — asked with its parenttype: a supplier may bear the name of the customer
				if not is_portal_user_of(existing_party, user):
					existing_party.append("portal_users", {"user": user})
					existing_party.flags.ignore_permissions = True
					# //// Neoffice — a required field the office left empty is not theirs to fill: the save died on it, and
					# //// their sign-in with it
					existing_party.flags.ignore_mandatory = True
					existing_party.save()
					# //// Neoffice — unless the save refused the row (neoffice_theme: a buyer the merchant took off)
					if is_portal_user_of(existing_party, user):
						keep_party_of_a_sign_in_link(user)
				return existing_party

	# //// Neoffice — the by-name match that used to sit here is removed (neoffice-maintenance#1756,
	# //// closing this file's "TO REVIEW" note). It linked a new portal account to any existing
	# //// Customer whose customer_name equalled the user's full name, so two people who share a
	# //// name shared one Customer and the second saw the first's orders, invoices and addresses.
	# //// Upstream create_party() always makes a new party; ERPNext appends a number when a
	# //// customer_name repeats, so no DuplicateEntryError results. The Portal User and Contact
	# //// lookups above still reunite a returning user with their own party.
	fullname = frappe.utils.get_fullname(user)

	# //// Create a new entity only if none exists
	party = frappe.new_doc(doctype)
	
	# //// Configuration based on the document type
	if doctype == "Customer":
		# //// Get the default currency
		company = frappe.defaults.get_user_default("Company")
		default_currency = frappe.get_cached_value('Company', company, 'default_currency')
		territory = get_root_of("Territory")

		# //// Configure the customer with the required fields
		party.update({
			"customer_name": fullname,
			"customer_type": "Individual",
			"territory": territory,
			# //// Neoffice — the root "All Customer Groups" is a group, which Customer.validate refuses when chosen
			# //// (erpnext 15.123, 7a227e048e): a login that has to open a customer died on it.
			"customer_group": _non_group_customer_group(),
			"default_currency": default_currency
		})
		
		# //// Neoffice — Webshop Settings belongs to the webshop app: a site without it has no such Single, and reading it
		# //// here ended the first login of every new portal user before the Customer was made.
		if frappe.db.exists("DocType", "Webshop Settings"):
			webshop_settings = frappe.get_single("Webshop Settings")
			if hasattr(webshop_settings, 'default_customer_group') and webshop_settings.default_customer_group:
				party.customer_group = webshop_settings.default_customer_group
	else:
		party.update({
			"supplier_name": fullname,
			"supplier_group": "All Supplier Groups",
			"supplier_type": "Individual",
		})

	# //// Neoffice — a second by-name match stood here (the same homonym bug as above,
	# //// neoffice-maintenance#1756); removed. ERPNext appends a number for a duplicate
	# //// customer_name, so the insert below does not collide.
	party.flags.ignore_mandatory = True
	try:
		party.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError as e:
		# //// Neoffice — this used to find the Customer with the same customer_name and link the user
		# //// to it, which merged two people who share a name (neoffice-maintenance#1756). Just log and
		# //// bail; ERPNext appends a number for a duplicate customer_name, so this path is not normally hit.
		frappe.log_error("Error inserting party (duplicate)", f"Duplicate error inserting {doctype}: {str(e)}")
		return None
	except Exception as e:
		frappe.log_error("Error inserting party", f"Error inserting {doctype}: {str(e)}")
		return None

	alternate_doctype = "Customer" if doctype == "Supplier" else "Supplier"

	# //// Check directly for the alternative entity
	has_alternate = False
	alt_contact_name = frappe.db.get_value("Contact", {"email_id": user})
	if alt_contact_name:
		alt_contact = frappe.get_doc("Contact", alt_contact_name)
		for link in alt_contact.links:
			if link.link_doctype == alternate_doctype:
				has_alternate = True
				break
	
	if has_alternate:
		contact_fullname = fullname + "-" + doctype
	else:
		contact_fullname = fullname

	try:
		create_party_contact(doctype, contact_fullname, user, party.name)
	except Exception as e:
		frappe.log_error("Error creating contact", f"Error creating contact for {doctype}: {str(e)}")

	keep_party_of_a_sign_in_link(user)  # //// Neoffice — the customer made at the first sign-in, and its contact
	return party

# //// Neoffice ▲▲▲ end of the rewritten create_customer_or_supplier (see its header above).


def create_party(doctype, fullname):
	party = frappe.new_doc(doctype)
	# Can't set parent party as group

	party.update(
		{
			f"{doctype.lower()}_name": fullname,
			f"{doctype.lower()}_type": "Individual",
		}
	)

	party.flags.ignore_mandatory = True
	party.insert(ignore_permissions=True)

	return party


# //// Neoffice — create_party_contact is upstream's but for the names it gives the contact (see inside).
def create_party_contact(doctype, fullname, user, party_name):
	contact = frappe.new_doc("Contact")
	# //// Neoffice — the User's own first and last names when it carries both: upstream wrote the
	# //// full name as the first name and none as the last, so the shop's checkout greeted a new
	# //// account with "Ana Rossi" as its first name and an empty last name, a required field
	# //// (neoffice-maintenance#691 D-9, 2026-09-25). A User with a single name keeps upstream's, and
	# //// so does a contact the caller names apart (the "-Customer" of a user who is a supplier too).
	names = frappe.db.get_value("User", user, ["first_name", "last_name"], as_dict=True) or {}
	first_name, last_name = (names.get("first_name") or "").strip(), (names.get("last_name") or "").strip()
	if first_name and last_name and fullname == frappe.utils.get_fullname(user):
		contact.update({"first_name": first_name, "last_name": last_name, "email_id": user})
	else:
		contact.update({"first_name": fullname, "email_id": user})
	contact.append("links", dict(link_doctype=doctype, link_name=party_name))
	contact.append("email_ids", dict(email_id=user, is_primary=True))
	contact.flags.ignore_mandatory = True
	contact.insert(ignore_permissions=True)


def party_exists(doctype, user):
	# check if contact exists against party and if it is linked to the doctype
	contact_name = frappe.db.get_value("Contact", {"email_id": user})
	if contact_name:
		contact = frappe.get_doc("Contact", contact_name)
		doctypes = [d.link_doctype for d in contact.links]
		return doctype in doctypes

	return False
