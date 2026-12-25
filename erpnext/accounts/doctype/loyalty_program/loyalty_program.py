# Copyright (c) 2018, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
# //// Neoffice — `cint` added to the import (a5f79d75b3, 2025-02-26 "update neov2") for the
# //// float_precision rounding below. Upstream: `from frappe.utils import flt, today`, placed
# //// AFTER the query_builder import — the reorder is ours too and will conflict cosmetically.
from frappe.utils import flt, today, cint
from frappe.query_builder.functions import Sum
# //// Neoffice — `Case` and `sbool` added to the imports for the three loyalty fixes below
# //// (neoffice-maintenance#1287, 2026-10-07). Upstream imports neither.
from frappe.query_builder import Case
from frappe.utils import sbool


class LoyaltyProgram(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from erpnext.accounts.doctype.loyalty_program_collection.loyalty_program_collection import (
			LoyaltyProgramCollection,
		)

		auto_opt_in: DF.Check
		collection_rules: DF.Table[LoyaltyProgramCollection]
		company: DF.Link | None
		conversion_factor: DF.Float
		cost_center: DF.Link | None
		customer_group: DF.Link | None
		customer_territory: DF.Link | None
		expense_account: DF.Link | None
		expiry_duration: DF.Int
		from_date: DF.Date
		loyalty_program_name: DF.Data
		loyalty_program_type: DF.Literal["Single Tier Program", "Multiple Tier Program"]
		to_date: DF.Date | None
	# end: auto-generated types

	def validate(self):
		self.validate_lowest_tier()

	def validate_lowest_tier(self):
		tiers = sorted(self.collection_rules, key=lambda x: flt(x.min_spent))
		if tiers and flt(tiers[0].min_spent) != 0:
			frappe.throw(
				_(
					"The lowest tier must have a minimum spent amount of 0. Customers need to be part of a tier as soon as they are enrolled in the program."
				)
			)


# //// Neoffice — added (no upstream equivalent), neoffice-maintenance#1287. A whitelisted function
# //// called from the desk (`frappe.call({args: {include_expired_entry: false}})`) receives the
# //// STRING "false", which is true in Python: the points dialog counted expired points (776 shown
# //// for 463 usable). Upstream has no coercion here. Keep as long as these functions stay
# //// whitelisted without type hints.
def _as_flag(value):
	"""A boolean sent by the desk arrives as "true"/"false"/"1"/"0": read it as what it says."""
	return bool(sbool(value))


# //// Neoffice — added (no upstream equivalent), neoffice-maintenance#1287. Upstream version-15
# //// picks the tier in the loop of `get_loyalty_program_details_with_points` that sorts the rules
# //// by min_spent DESCENDING, always takes the first one (`i == 0`) and only steps down while
# //// `spent <= min_spent`: it returns the tier just ABOVE the right one (CHF 8'163.77 with a tier
# //// from CHF 8'000 and the next from CHF 10'000 came out in the CHF 10'000 tier), and every
# //// customer earned points at the wrong factor. Upstream fixed it on `develop` (ascending sort,
# //// `>=`); version-15 still has the inverted loop at v15.123.0. This is the same rule as that fix.
# //// Drop it for upstream's loop once a version-15 release carries it.
# //// Frappe 16: upstream's loop now applies this same rule; ours is still used (it reads the
# //// thresholds as numbers and our tier tests call it). It can be dropped with those tests.
def get_tier_for_spent(collection_rules, spent):
	"""The tier of a customer who has spent `spent`: the rule with the highest `min_spent` that the
	spend has reached. Under every threshold: the lowest tier (a single tier program applies to
	everyone, whatever its threshold). No rules: no tier."""
	rules = sorted(collection_rules or [], key=lambda rule: flt(rule.get("min_spent")))
	if not rules:
		return None

	tier = rules[0]
	for rule in rules:
		if flt(spent) < flt(rule.get("min_spent")):
			break
		tier = rule
	return tier


def get_loyalty_details(
	customer, loyalty_program, expiry_date=None, company=None, include_expired_entry=False
):
	if not expiry_date:
		expiry_date = today()

	# //// Neoffice — `include_expired_entry` arrives as the string "false" from the desk, which is
	# //// true in Python; coerced with `_as_flag` (f57e2b76e9, neoffice-maintenance#1287).
	include_expired_entry = _as_flag(include_expired_entry)

	LoyaltyPointEntry = frappe.qb.DocType("Loyalty Point Entry")

	# //// Neoffice — upstream: `Sum(LoyaltyPointEntry.purchase_amount)` over EVERY row. Paying an
	# //// invoice with points writes one negative row per earn row it consumes, and each of them
	# //// copies the invoice total into `purchase_amount` (sales_invoice.apply_loyalty_points), so the
	# //// invoice was added to `total_spent` once per row: CHF 8'163.77 shown for CHF 7'368.75 really
	# //// spent, which pushed the customer into a higher tier. Only the rows that EARN count here
	# //// (neoffice-maintenance#1287, 2026-10-07). Drop when upstream stops recopying the total.
	earned_amount = (
		Case()
		.when(
			(LoyaltyPointEntry.redeem_against.isnull()) | (LoyaltyPointEntry.redeem_against == ""),
			LoyaltyPointEntry.purchase_amount,
		)
		.else_(0)
	)

	query = (
		frappe.qb.from_(LoyaltyPointEntry)
		.select(
			Sum(LoyaltyPointEntry.loyalty_points).as_("loyalty_points"),
			# //// Neoffice — see the block marker above: sums earn rows only
			Sum(earned_amount).as_("total_spent"),
		)
		.where(
			(LoyaltyPointEntry.customer == customer)
			& (LoyaltyPointEntry.loyalty_program == loyalty_program)
			& (LoyaltyPointEntry.posting_date <= expiry_date)
		)
		.groupby(LoyaltyPointEntry.customer)
	)

	if company:
		query = query.where(LoyaltyPointEntry.company == company)

	if not include_expired_entry:
		query = query.where(LoyaltyPointEntry.expiry_date >= expiry_date)

	loyalty_point_details = query.run(as_dict=True)

	if loyalty_point_details:
		return loyalty_point_details[0]
	else:
		return {"loyalty_points": 0, "total_spent": 0}


@frappe.whitelist()
def get_loyalty_program_details_with_points(
	customer,
	loyalty_program=None,
	expiry_date=None,
	company=None,
	silent=False,
	include_expired_entry=False,
	current_transaction_amount=0,
):
	frappe.has_permission("Customer", doc=customer, throw=True)

	# //// Neoffice — flags and amounts arrive as strings from the desk (see `_as_flag`), and
	# //// `total_spent + "0"` raised a TypeError. neoffice-maintenance#1287.
	silent = _as_flag(silent)
	include_expired_entry = _as_flag(include_expired_entry)
	current_transaction_amount = flt(current_transaction_amount)

	lp_details = get_loyalty_program_details(customer, loyalty_program, company=company, silent=silent)
	loyalty_program = frappe.get_doc("Loyalty Program", loyalty_program)
	loyalty_details = get_loyalty_details(
		customer, loyalty_program.name, expiry_date, company, include_expired_entry
	)
	lp_details.update(loyalty_details)

	# //// Neoffice — upstream: a loop over the rules sorted DESCENDING that always took the first
	# //// and stepped down while `spent <= min_spent`, i.e. the tier above the right one. See
	# //// `get_tier_for_spent`. neoffice-maintenance#1287.
	tier = get_tier_for_spent(
		[d.as_dict() for d in loyalty_program.collection_rules],
		flt(lp_details.total_spent) + current_transaction_amount,
	)
	# //// Neoffice — see the block marker above: corrected tier lookup
	if tier:
		lp_details.tier_name = tier.tier_name
		lp_details.collection_factor = tier.collection_factor

	return lp_details


@frappe.whitelist()
def get_loyalty_program_details(
	customer,
	loyalty_program=None,
	expiry_date=None,
	company=None,
	silent=False,
	include_expired_entry=False,
):
	# The customer is what the caller is entitled to, not the programme: a check on Loyalty Program
	# would be read-only to System Manager and deny every role that fills in the calling forms.
	frappe.has_permission("Customer", doc=customer, throw=True)

	lp_details = frappe._dict()
	# //// Neoffice — `silent` sent by the desk is a string too (see `_as_flag`). #1287.
	silent = _as_flag(silent)

	if not loyalty_program:
		loyalty_program = frappe.db.get_value("Customer", customer, "loyalty_program")

		if not loyalty_program and not silent:
			frappe.throw(_("Customer isn't enrolled in any Loyalty Program"))
		elif silent and not loyalty_program:
			return frappe._dict({"loyalty_programs": None})

	if not company:
		company = frappe.db.get_default("company") or frappe.get_all("Company")[0].name

	loyalty_program = frappe.get_doc("Loyalty Program", loyalty_program)
	lp_details.update({"loyalty_program": loyalty_program.name})
	lp_details.update(loyalty_program.as_dict())
	return lp_details


@frappe.whitelist()
def get_redeemption_factor(loyalty_program=None, customer=None):
	# both call sites send only `loyalty_program`, so the calling form is the boundary; the customer branch stays guarded
	if not (frappe.has_permission("Sales Invoice") or frappe.has_permission("POS Invoice")):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	if customer:
		frappe.has_permission("Customer", doc=customer, throw=True)

	customer_loyalty_program = None
	if not loyalty_program:
		customer_loyalty_program = frappe.db.get_value("Customer", customer, "loyalty_program")
		loyalty_program = customer_loyalty_program
	if loyalty_program:
		return frappe.db.get_value("Loyalty Program", loyalty_program, "conversion_factor")
	else:
		frappe.throw(_("Customer isn't enrolled in any Loyalty Program"))


def validate_loyalty_points(ref_doc, points_to_redeem):
	posting_date = None

	if ref_doc.doctype == "Sales Invoice":
		posting_date = ref_doc.posting_date
	else:
		posting_date = today()

	loyalty_program = get_loyalty_program(ref_doc)

	if (
		loyalty_program
		and frappe.db.get_value("Loyalty Program", loyalty_program, ["company"]) != ref_doc.company
	):
		frappe.throw(_("The Loyalty Program isn't valid for the selected company"))

	if loyalty_program and points_to_redeem:
		if points_to_redeem < 0:
			frappe.throw(_("Loyalty Points to redeem must be greater than 0."))

		loyalty_program_details = get_loyalty_program_details_with_points(
			ref_doc.customer, loyalty_program, posting_date, ref_doc.company
		)

		if points_to_redeem > loyalty_program_details.loyalty_points:
			frappe.throw(_("You don't have enough Loyalty Points to redeem"))

		loyalty_amount = get_loyalty_amount(loyalty_program, points_to_redeem)

		total_amount = ref_doc.grand_total if ref_doc.is_rounded_total_disabled() else ref_doc.rounded_total
		if loyalty_amount > total_amount:
			frappe.throw(_("You can't redeem Loyalty Points having more value than the Total Amount."))

		ref_doc.loyalty_amount = loyalty_amount
		if not ref_doc.loyalty_points and ref_doc.loyalty_points != points_to_redeem:
			ref_doc.loyalty_points = points_to_redeem

		if ref_doc.doctype == "Sales Invoice":
			ref_doc.loyalty_program = loyalty_program
			if not ref_doc.loyalty_redemption_account:
				ref_doc.loyalty_redemption_account = loyalty_program_details.expense_account

			if not ref_doc.loyalty_redemption_cost_center:
				ref_doc.loyalty_redemption_cost_center = loyalty_program_details.cost_center

		elif ref_doc.doctype == "Sales Order":
			return loyalty_amount


def get_loyalty_program(ref_doc):
	return ref_doc.get("loyalty_program") or frappe.db.get_value(
		"Customer", ref_doc.customer, "loyalty_program"
	)


def get_loyalty_amount(loyalty_program, points_to_redeem):
	conversion_factor = frappe.get_cached_value("Loyalty Program", loyalty_program, "conversion_factor")
	# //// Neoffice — upstream returns the product with no precision, which keeps the full binary tail; the redeemed
	# //// amount then failed the "more value than the Total Amount" check on rounding noise. Ours rounds to the site's
	# //// float_precision (a5f79d75b3, 2025-02-26). Both readers (the check and the paid amount) get the same figure.
	float_precision = cint(frappe.db.get_default("float_precision")) or 2
	return flt(points_to_redeem * conversion_factor, float_precision)
