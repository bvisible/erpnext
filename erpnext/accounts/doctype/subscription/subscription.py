# Copyright (c) 2018, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils.data import (
	add_days,
	add_months,
	add_to_date,
	cint,
	date_diff,
	flt,
	get_last_day,
	get_link_to_form,
	getdate,
	nowdate,
)

from erpnext import get_default_company, get_default_cost_center
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
	get_accounting_dimensions,
)
from erpnext.accounts.doctype.subscription_plan.subscription_plan import get_plan_rate
from erpnext.stock.doctype.item.item import get_item_defaults


class InvoiceCancelled(frappe.ValidationError):
	pass


class InvoiceNotCancelled(frappe.ValidationError):
	pass


DateTimeLikeObject = str | date

# //// Neoffice — the most periods a subscription that fell behind is billed for in ONE pass (neoffice-maintenance#1556, see
# //// Subscription.process). A month of a daily plan: a delay shrinks by 31 a night, and no run is asked for hundreds of invoices.
MAX_CATCH_UP_PERIODS = 31


class Subscription(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from erpnext.accounts.doctype.subscription_plan_detail.subscription_plan_detail import (
			SubscriptionPlanDetail,
		)

		additional_discount_amount: DF.Currency
		additional_discount_percentage: DF.Percent
		apply_additional_discount: DF.Literal["", "Grand Total", "Net Total"]
		cancel_at_period_end: DF.Check
		cancelation_date: DF.Date | None
		company: DF.Link | None
		cost_center: DF.Link | None
		current_invoice_end: DF.Date | None
		current_invoice_start: DF.Date | None
		days_until_due: DF.Int
		end_date: DF.Date | None
		follow_calendar_months: DF.Check
		generate_invoice_at: DF.Literal[
			"End of the current subscription period",
			"Beginning of the current subscription period",
			"Days before the current subscription period",
		]
		generate_new_invoices_past_due_date: DF.Check
		number_of_days: DF.Int
		party: DF.DynamicLink
		party_type: DF.Link
		plans: DF.Table[SubscriptionPlanDetail]
		purchase_tax_template: DF.Link | None
		sales_tax_template: DF.Link | None
		start_date: DF.Date | None
		status: DF.Literal["", "Trialing", "Active", "Grace Period", "Cancelled", "Unpaid", "Completed"]
		submit_invoice: DF.Check
		trial_period_end: DF.Date | None
		trial_period_start: DF.Date | None
	# end: auto-generated types

	def before_insert(self):
		# update start just before the subscription doc is created
		self.update_subscription_period(self.start_date)

	# //// Neoffice — upstream's `after_insert`, kept under another name so that nothing calls it. Frappe 16 bills a
	# //// subscription the moment it is created, with the rights of whoever creates it: a coach who signs a member up was
	# //// refused (« Item », « Sales Invoice »), and preparing a contract issued its invoices. Creating a subscription is
	# //// not invoicing: the nightly pass bills what is due (process_all), in the system's name, as on Frappe 15.
	# //// Upstream's own tests call this after they create one (test_subscription.create_subscription).
	def bill_what_is_due_at_creation(self) -> None:
		if frappe.flags.in_import or frappe.flags.in_migrate:
			return

		if getdate(self.start_date) > getdate(nowdate()):
			return

		self.generate_invoices_till_date()

	def generate_invoices_till_date(self) -> None:
		"""
		Catch up a freshly created subscription by billing every elapsed period
		from the start date up to today, then advancing the status (e.g. cancelling
		if the end date has been crossed). Stops early when no further invoice is due
		or an outstanding invoice blocks billing (per `generate_new_invoices_past_due_date`).
		"""
		# //// Neoffice — the bound of MAX_CATCH_UP_PERIODS applies to the billing at creation too (new in Frappe
		# //// 16): no request is asked for hundreds of invoices, the nightly pass bills the rest (maintenance#1556).
		periods = 0
		while periods < MAX_CATCH_UP_PERIODS and getdate(self._next_invoice_trigger_date()) <= getdate(nowdate()):
			periods += 1  # //// Neoffice — see above
			period_start = self.current_invoice_start
			self.process(posting_date=self._next_invoice_trigger_date())

			if self.status == "Cancelled" or getdate(self.current_invoice_start) == getdate(period_start):
				break

			if not self.generate_new_invoices_past_due_date:
				break

	def _next_invoice_trigger_date(self) -> DateTimeLikeObject:
		if self.generate_invoice_at == "Beginning of the current subscription period":
			return self.current_invoice_start
		if self.generate_invoice_at == "Days before the current subscription period":
			return add_days(self.current_invoice_start, -self.number_of_days)
		return self.current_invoice_end

	def update_subscription_period(self, date: DateTimeLikeObject | None = None):
		"""
		Subscription period is the period to be billed. This method updates the
		beginning of the billing period and end of the billing period.
		The beginning of the billing period is represented in the doctype as
		`current_invoice_start` and the end of the billing period is represented
		as `current_invoice_end`.
		"""
		self.current_invoice_start = self.get_current_invoice_start(date)
		self.current_invoice_end = self.get_current_invoice_end(self.current_invoice_start)

	def _get_subscription_period(self, date: DateTimeLikeObject | None = None):
		_current_invoice_start = self.get_current_invoice_start(date)
		_current_invoice_end = self.get_current_invoice_end(_current_invoice_start)

		return _current_invoice_start, _current_invoice_end

	def get_current_invoice_start(self, date: DateTimeLikeObject | None = None) -> DateTimeLikeObject:
		"""
		This returns the date of the beginning of the current billing period.
		If the `date` parameter is not given , it will be automatically set as today's
		date.
		"""
		_current_invoice_start = None

		if self.trial_period_end and getdate(self.trial_period_end) > getdate(self.start_date):
			_current_invoice_start = add_days(self.trial_period_end, 1)
		elif date:
			_current_invoice_start = date
		elif self.trial_period_start and self.is_trialling():
			_current_invoice_start = self.trial_period_start
		else:
			_current_invoice_start = nowdate()

		return _current_invoice_start

	def get_current_invoice_end(self, date: DateTimeLikeObject | None = None) -> DateTimeLikeObject:
		"""
		This returns the date of the end of the current billing period.
		If the subscription is in trial period, it will be set as the end of the
		trial period.
		If is not in a trial period, it will be `x` days from the beginning of the
		current billing period where `x` is the billing interval from the
		`Subscription Plan` in the `Subscription`.
		"""
		_current_invoice_end = None

		if self.is_trialling() and getdate(date) < getdate(self.trial_period_end):
			_current_invoice_end = self.trial_period_end
		else:
			billing_cycle_info = self.get_billing_cycle_data()
			if billing_cycle_info:
				if getdate(self.start_date) < getdate(date):
					_current_invoice_end = add_to_date(self.start_date, **billing_cycle_info)

					# For cases where trial period is for an entire billing interval
					if getdate(self.current_invoice_end) < getdate(date):
						_current_invoice_end = add_to_date(date, **billing_cycle_info)
				else:
					_current_invoice_end = add_to_date(date, **billing_cycle_info)
			else:
				_current_invoice_end = get_last_day(date)

			if self.follow_calendar_months:
				# Sets the end date
				# eg if date is 17-Feb-2022, the invoice will be generated per month ie
				# the invoice will be created from 17 Feb to 28 Feb
				billing_info = self.get_billing_cycle_and_interval()
				billing_interval_count = billing_info[0]["billing_interval_count"]
				_end = add_months(getdate(date), billing_interval_count - 1)
				_current_invoice_end = get_last_day(_end)

			if self.end_date and getdate(_current_invoice_end) > getdate(self.end_date):
				_current_invoice_end = self.end_date

		return _current_invoice_end

	@staticmethod
	def validate_plans_billing_cycle(billing_cycle_data: list[dict[str, str]]) -> None:
		"""
		Makes sure that all `Subscription Plan` in the `Subscription` have the
		same billing interval
		"""
		if billing_cycle_data and len(billing_cycle_data) != 1:
			frappe.throw(_("You can only have Plans with the same billing cycle in a Subscription"))

	def get_billing_cycle_and_interval(self) -> list[dict[str, str]]:
		"""
		Returns a dict representing the billing interval and cycle for this `Subscription`.
		You shouldn't need to call this directly. Use `get_billing_cycle` instead.
		"""
		plan_names = [plan.plan for plan in self.plans]

		subscription_plan = frappe.qb.DocType("Subscription Plan")
		billing_info = (
			frappe.qb.from_(subscription_plan)
			.select(subscription_plan.billing_interval, subscription_plan.billing_interval_count)
			.distinct()
			.where(subscription_plan.name.isin(plan_names))
		).run(as_dict=1)

		return billing_info

	def get_billing_cycle_data(self) -> dict[str, int]:
		"""
		Returns dict contain the billing cycle data.
		You shouldn't need to call this directly. Use `get_billing_cycle` instead.
		"""
		billing_info = self.get_billing_cycle_and_interval()
		if not billing_info:
			return None

		data = dict()
		interval = billing_info[0]["billing_interval"]
		interval_count = billing_info[0]["billing_interval_count"]

		if interval not in ["Day", "Week"]:
			data["days"] = -1

		if interval == "Day":
			data["days"] = interval_count - 1
		elif interval == "Week":
			data["days"] = interval_count * 7 - 1
		elif interval == "Month":
			data["months"] = interval_count
		elif interval == "Year":
			data["years"] = interval_count

		return data

	def set_subscription_status(self, posting_date: DateTimeLikeObject | None = None) -> None:
		"""
		Sets the status of the `Subscription`
		"""
		if self.status == "Cancelled":
			return

		if self.is_trialling():
			self.status = "Trialing"
		elif (
			not self.has_outstanding_invoice()
			and self.end_date
			and getdate(posting_date) > getdate(self.end_date)
		):
			self.status = "Completed"
		elif self.is_past_grace_period():
			self.status = self.get_status_for_past_grace_period()
			self.cancelation_date = getdate(posting_date) if self.status == "Cancelled" else None
		elif self.current_invoice_is_past_due() and not self.is_past_grace_period():
			self.status = "Grace Period"
		elif not self.has_outstanding_invoice():
			self.status = "Active"

	def is_trialling(self) -> bool:
		"""
		Returns `True` if the `Subscription` is in trial period.
		"""
		return not self.period_has_passed(self.trial_period_end)

	@staticmethod
	def period_has_passed(
		end_date: DateTimeLikeObject, posting_date: DateTimeLikeObject | None = None
	) -> bool:
		"""
		Returns true if the given `end_date` has passed
		"""
		# todo: test for illegal time
		if not end_date:
			return True

		return getdate(posting_date) > getdate(end_date)

	def get_status_for_past_grace_period(self) -> str:
		cancel_after_grace = cint(frappe.get_value("Subscription Settings", None, "cancel_after_grace"))
		status = "Unpaid"

		if cancel_after_grace:
			status = "Cancelled"

		return status

	def is_past_grace_period(self, posting_date: DateTimeLikeObject | None = None) -> bool:
		"""
		Returns `True` if the grace period for the `Subscription` has passed
		"""
		if not self.current_invoice_is_past_due(posting_date):
			return False

		grace_period = cint(frappe.get_value("Subscription Settings", None, "grace_period"))
		return getdate(posting_date) > getdate(add_days(self.current_invoice.due_date, grace_period))

	def current_invoice_is_past_due(self, posting_date: DateTimeLikeObject | None = None) -> bool:
		"""
		Returns `True` if the current generated invoice is overdue
		"""
		if not self.current_invoice or self.is_paid(self.current_invoice):
			return False

		if not self.current_invoice.due_date:
			return False

		return getdate(posting_date) > getdate(self.current_invoice.due_date)

	@property
	def invoice_document_type(self) -> str:
		return "Sales Invoice" if self.party_type == "Customer" else "Purchase Invoice"

	def validate(self) -> None:
		self.validate_trial_period()
		self.validate_plans_billing_cycle(self.get_billing_cycle_and_interval())
		self.validate_end_date()
		self.validate_to_follow_calendar_months()
		if not self.cost_center:
			self.cost_center = get_default_cost_center(self.get("company"))

		if self.is_new():
			self.set_subscription_status()

		self.validate_party_billing_currency()

	def validate_party_billing_currency(self):
		"""
		Subscription should be of the same currency as the Party's default billing currency or company default.
		"""
		if self.party:
			party_billing_currency = frappe.get_cached_value(
				self.party_type, self.party, "default_currency"
			) or frappe.get_cached_value("Company", self.company, "default_currency")

			plans = [x.plan for x in self.plans]
			subscription_plan_currencies = frappe.db.get_all(
				"Subscription Plan", filters={"name": ("in", plans)}, fields=["name", "currency"]
			)
			unsupported_plans = []
			for x in subscription_plan_currencies:
				# //// Neoffice — null guard added. Upstream compares the plan currency to the party billing
				# //// currency straight away, so a Subscription Plan with an empty currency (or a customer with
				# //// no billing currency) was reported as an "unsupported plan" and blocked the subscription.
				# //// Origin: none of the commits in v15.89.0..HEAD carries a rationale — TO REVIEW.
				if x.currency and party_billing_currency and x.currency != party_billing_currency: # //// added x.currency and party_billing_currency and
					unsupported_plans.append("{}".format(get_link_to_form("Subscription Plan", x.name)))

			if unsupported_plans:
				unsupported_plans = [
					_(
						"Below Subscription Plans are of different currency to the party default billing currency/Company currency: {0}"
					).format(frappe.bold(party_billing_currency)),
					*unsupported_plans,
				]

				frappe.throw(
					unsupported_plans, frappe.ValidationError, "Unsupported Subscription Plans", as_list=True
				)

	def validate_trial_period(self) -> None:
		"""
		Runs sanity checks on trial period dates for the `Subscription`
		"""
		if self.trial_period_start and self.trial_period_end:
			if getdate(self.trial_period_end) < getdate(self.trial_period_start):
				frappe.throw(_("Trial Period End Date Cannot be before Trial Period Start Date"))

		if self.trial_period_start and not self.trial_period_end:
			frappe.throw(_("Both Trial Period Start Date and Trial Period End Date must be set"))

		if self.trial_period_start and getdate(self.trial_period_start) > getdate(self.start_date):
			frappe.throw(_("Trial Period Start date cannot be after Subscription Start Date"))

	def validate_end_date(self) -> None:
		if not self.plans:
			return

		billing_cycle_info = self.get_billing_cycle_data()
		if not billing_cycle_info:
			return

		end_date = add_to_date(self.start_date, **billing_cycle_info)

		# //// Neoffice — upstream refuses an end date that is not AFTER the last day of the first billing period (`<=`). A membership
		# //// paid for one period ends exactly there: a club that does not renew in its members' name seals each one at
		# //// start + one cycle - 1 day, and that day was refused at creation (or, written around the validation, by a "Subscription
		# //// failed" every night, neoffice-maintenance#1500). That day is accepted; an earlier one, which would cut the period, is not.
		# //// To propose upstream.
		if self.end_date and getdate(self.end_date) < getdate(end_date):
			frappe.throw(
				_("Subscription End Date must be after {0} as per the subscription plan").format(end_date)
			)

	def validate_to_follow_calendar_months(self) -> None:
		if not self.follow_calendar_months:
			return

		billing_info = self.get_billing_cycle_and_interval()

		if not self.end_date:
			frappe.throw(_("Subscription End Date is mandatory to follow calendar months"))

		if billing_info[0]["billing_interval"] != "Month":
			frappe.throw(_("Billing Interval in Subscription Plan must be Month to follow calendar months"))

	def generate_invoice(
		self,
		from_date: DateTimeLikeObject | None = None,
		to_date: DateTimeLikeObject | None = None,
		posting_date: DateTimeLikeObject | None = None,
	) -> Document:
		"""
		Creates a `Invoice` for the `Subscription`, updates `self.invoices` and
		saves the `Subscription`.
		Backwards compatibility
		"""
		return self.create_invoice(from_date=from_date, to_date=to_date, posting_date=posting_date)

	def create_invoice(
		self,
		from_date: DateTimeLikeObject | None = None,
		to_date: DateTimeLikeObject | None = None,
		posting_date: DateTimeLikeObject | None = None,
	) -> Document:
		"""
		Creates a `Invoice`, submits it and returns it
		"""
		# For backward compatibility
		# Earlier subscription didn't had any company field
		company = self.get("company") or get_default_company()
		if not company:
			frappe.throw(
				_(
					"Company is mandatory for generating an invoice. Please set a default company in Global Defaults."
				)
			)

		invoice = frappe.new_doc(self.invoice_document_type)
		invoice.company = company
		# //// Neoffice — carries our `customer_reference` Custom Field from the Subscription onto the
		# //// generated invoice (f032a768e2, 2024-09-23 "last updates" — the commit gives no rationale,
		# //// TO REVIEW). It is the reference the customer must quote on the payment; without it the QR
		# //// invoice and the bank reconciliation lose the link. Both fields are Custom Fields, so this
		# //// line raises AttributeError on a site that does not have them.
		# //// Neoffice — customer_reference is a site Custom Field (json_updates / hub config), absent on a
		# //// bare bench: read it with .get() so invoices can still be generated without it (upstream
		# //// test_subscription died on AttributeError, 2026-09-04).
		invoice.customer_reference = self.get("customer_reference")
		invoice.set_posting_time = 1

		if self.generate_invoice_at == "Beginning of the current subscription period":
			invoice.posting_date = self.current_invoice_start
		elif self.generate_invoice_at == "Days before the current subscription period":
			# //// Neoffice — upstream: `invoice.posting_date = posting_date or self.current_invoice_start`.
			# //// Ours always computes the date the plan asks for ("Days before the current subscription
			# //// period"), ignoring the posting_date the caller passed — so an invoice generated late (a
			# //// missed scheduler run, a manual catch-up) is still dated the day it should have been.
			# //// Origin: c9578a74f6 (2024-02-02 "fix date behaviour"), no further rationale — TO REVIEW.
			invoice.posting_date = add_days(self.current_invoice_start, -1 * self.number_of_days) # ////posting_date or self.current_invoice_start
		else:
			# A period cut short by cancellation is billed on its last day
			invoice.posting_date = min(
				getdate(to_date or self.current_invoice_end), getdate(self.current_invoice_end)
			)

		invoice.cost_center = self.cost_center

		if self.invoice_document_type == "Sales Invoice":
			invoice.customer = self.party
		else:
			invoice.supplier = self.party
			tax_withholding_category, tax_withholding_group = frappe.get_cached_value(
				"Supplier", self.party, ["tax_withholding_category", "tax_withholding_group"]
			)
			if tax_withholding_category or tax_withholding_group:
				invoice.apply_tds = 1

		# Add currency to invoice
		invoice.currency = frappe.db.get_value("Subscription Plan", {"name": self.plans[0].plan}, "currency")

		# Add dimensions in invoice for subscription:
		accounting_dimensions = get_accounting_dimensions()

		for dimension in accounting_dimensions:
			if self.get(dimension):
				invoice.update({dimension: self.get(dimension)})

		# Subscription is better suited for service items. I won't update `update_stock`
		# for that reason
		items_list = self.get_items_from_plans(self.plans, is_prorate(), to_date)

		for item in items_list:
			invoice.append("items", item)

		# Taxes
		tax_template = ""

		if self.invoice_document_type == "Sales Invoice" and self.sales_tax_template:
			tax_template = self.sales_tax_template
		if self.invoice_document_type == "Purchase Invoice" and self.purchase_tax_template:
			tax_template = self.purchase_tax_template

		if tax_template:
			invoice.taxes_and_charges = tax_template
			invoice.set_taxes()

		# Due date
		if self.days_until_due:
			invoice.append(
				"payment_schedule",
				{
					"due_date": add_days(invoice.posting_date, cint(self.days_until_due)),
					"invoice_portion": 100,
				},
			)

		# Discounts
		if self.is_trialling():
			invoice.additional_discount_percentage = 100
		else:
			if self.additional_discount_percentage:
				invoice.additional_discount_percentage = self.additional_discount_percentage

			if self.additional_discount_amount:
				invoice.discount_amount = self.additional_discount_amount

			if self.additional_discount_percentage or self.additional_discount_amount:
				discount_on = self.apply_additional_discount
				invoice.apply_discount_on = discount_on if discount_on else "Grand Total"

		# Subscription period
		invoice.subscription = self.name
		invoice.from_date = from_date or self.current_invoice_start
		invoice.to_date = to_date or self.current_invoice_end

		invoice.flags.ignore_mandatory = True

		invoice.set_missing_values()
		invoice.save()

		if self.submit_invoice:
			invoice.submit()

		return invoice

	def get_items_from_plans(
		self, plans: list[dict[str, str]], prorate: int = 0, to_date: DateTimeLikeObject | None = None
	) -> list[dict]:
		"""
		Returns the `Item`s linked to `Subscription Plan`
		"""

		prorate_factor = 1
		if prorate:
			prorate_factor = get_prorata_factor(
				self.current_invoice_end,
				self.current_invoice_start,
				cint(
					self.generate_invoice_at
					in [
						"Beginning of the current subscription period",
						"Days before the current subscription period",
					]
				),
			)

		items = []
		party = self.party
		for plan in plans:
			plan_doc = frappe.get_doc("Subscription Plan", plan.plan)

			item_code = plan_doc.item

			if self.party_type == "Customer":
				deferred_field = "enable_deferred_revenue"
			else:
				deferred_field = "enable_deferred_expense"

			deferred = frappe.db.get_value("Item", item_code, deferred_field)

			item = {
				"item_code": item_code,
				"qty": plan.qty,
				"rate": get_plan_rate(
					plan.plan,
					plan.qty,
					party,
					self.current_invoice_start,
					self.current_invoice_end,
					prorate_factor,
				),
				"cost_center": plan_doc.cost_center,
			}

			if deferred:
				item.update(
					{
						deferred_field: deferred,
						"service_start_date": self.current_invoice_start,
						"service_end_date": to_date or self.current_invoice_end,
					}
				)

			accounting_dimensions = get_accounting_dimensions()

			for dimension in accounting_dimensions:
				if plan_doc.get(dimension):
					item.update({dimension: plan_doc.get(dimension)})

			items.append(item)

		return items

	@frappe.whitelist()
	def process(self, posting_date: DateTimeLikeObject | None = None) -> bool:
		"""
		To be called by task periodically. It checks the subscription and takes appropriate action
		as need be. It calls either of these methods depending the `Subscription` status:
		1. `process_for_active`
		2. `process_for_past_due`
		"""
		# Snapshot before update_subscription_period() below can roll this forward,
		# so the cancel_at_period_end check further down still targets the period
		# that just ended, not the next one.
		current_period_end = self.current_invoice_end

		# //// Neoffice — a subscription that fell behind is billed up to today, a bounded number of periods per pass
		# //// (neoffice-maintenance#1556). Upstream bills ONE period per pass, so a daily plan that took five days of delay (an
		# //// instance switched off, a run that failed, an unpaid invoice that held the gate shut) kept them for ever: each night
		# //// created the invoice of the period five days back, and the delay never shrank. The loop asks the same gates as the
		# //// single pass did, before every period (an outstanding invoice still holds it shut), and a period that begins after the
		# //// end date of the subscription is not billed (upstream let the day after the end through, once).
		# //// A subscription set to cancel at the end of its period bills that one period only, then upstream's check below
		# //// (on the snapshot above, merged with v15.123.0) cancels it: the loop would otherwise bill the periods after it.
		billed = 0
		while (
			billed < MAX_CATCH_UP_PERIODS
			and not (self.cancel_at_period_end and billed)
			and not self.is_current_invoice_generated(self.current_invoice_start, self.current_invoice_end)
			and self.can_generate_new_invoice(posting_date)
			and not (self.end_date and getdate(self.current_invoice_start) > getdate(self.end_date))
		):
			self.generate_invoice(posting_date=posting_date)
			if self.end_date:
				next_start = add_days(self.current_invoice_end, 1)

				if getdate(next_start) > getdate(self.end_date):
					if self.cancel_at_period_end:
						self.cancel_subscription()
					else:
						self.set_subscription_status(posting_date=posting_date)

					self.save()
					return
			self.update_subscription_period(add_days(self.current_invoice_end, 1))
			billed += 1  # //// Neoffice — the periods billed in this pass, see above

		# //// Neoffice — upstream's `elif`: the period only rolls forward when nothing was billed in this pass
		if not billed and posting_date and getdate(posting_date) > getdate(self.current_invoice_end):
			# //// Neoffice — Frappe 16: upstream's own condition, the period does not move past the end date.
			if not (self.end_date and getdate(self.current_invoice_end) >= getdate(self.end_date)):
				self.update_subscription_period()
		# //// END Neoffice ////

		if self.cancel_at_period_end and (
			getdate(posting_date) >= getdate(current_period_end)
			or (self.end_date and getdate(posting_date) >= getdate(self.end_date))
		):
			self.cancel_subscription()

		self.set_subscription_status(posting_date=posting_date)

		self.save()

	def can_generate_new_invoice(self, posting_date: DateTimeLikeObject | None = None) -> bool:
		if self.cancelation_date:
			return False

		if self.has_outstanding_invoice() and not self.generate_new_invoices_past_due_date:
			return False

		# //// Neoffice — Frappe 16: upstream now tests `>=` too (`_next_invoice_trigger_date`), the same three
		# //// dates as ours below, and also caps the late window at one billing cycle past the period end. That
		# //// cap is left out: it refuses the old periods of a delayed subscription, and `process()` would then
		# //// roll past them unbilled; its loop (MAX_CATCH_UP_PERIODS) bounds a pass (neoffice-maintenance#1556).
		if self.generate_invoice_at == "Beginning of the current subscription period" and (
				# //// Neoffice — the three date tests in this method were changed from `==` to `>=`. The
				# //// change predates the root commit e8aaf3e9d7 (2026-02-02), where this repository's
				# //// history was squashed, so git no longer holds who wrote it or why; the SHAs an earlier
				# //// marker pass cited here (c9578a74f6, c2a51c7b50) exist in no repository.
				# //// Upstream only generates an invoice on the EXACT day, and
				# //// process() only rolls the period forward once its END has passed — so a scheduler that
				# //// missed the boundary day (instance down, backlog, an outstanding invoice holding the
				# //// gate shut) skips that period and never lands on a boundary again: the subscription
				# //// stops billing for good. Ours catches up one period per run, and generate_invoice()
				# //// dates the invoice on the day it should have had. The re-indentation of the surrounding
				# //// conditions is ours too and will conflict cosmetically.
				# //// The `or self.is_new_subscription()` escape that sat on this line (same origin) is
				# //// dropped: it was only ever reached when posting_date < current_invoice_start — a period
				# //// that has NOT started — so it billed a future or trialling subscription on the day it
				# //// was created, with a posting_date in the future (measured 2026-09-04 on a throwaway
				# //// site: start_date = today + 1 month gave a 900 invoice dated 2026-10-04 issued on
				# //// 2026-09-04; a trial gave one dated 2026-10-05). A subscription created mid-period is
				# //// unaffected — posting_date >= current_invoice_start already holds for it.
				getdate(posting_date) >= getdate(self.current_invoice_start) # //// changed from == to >=
		):
			return True
		elif self.generate_invoice_at == "Days before the current subscription period" and (
				getdate(posting_date) >= getdate(add_days(self.current_invoice_start, -1 * self.number_of_days)) # //// changed from == to >=
		):
			return True
		elif getdate(posting_date) >= getdate(self.current_invoice_end): # //// changed from == to >=
			return True
		else:
			return False

	def is_current_invoice_generated(
		self,
		_current_start_date: DateTimeLikeObject | None = None,
		_current_end_date: DateTimeLikeObject | None = None,
	) -> bool:
		if not (_current_start_date and _current_end_date):
			_current_start_date, _current_end_date = self._get_subscription_period(
				date=add_days(self.current_invoice_end, 1)
			)

		if self.end_date and getdate(_current_start_date) > getdate(self.end_date):
			return True

		invoice = self.current_invoice
		if invoice:
			if invoice.get("from_date"):
				return getdate(invoice.from_date) == getdate(_current_start_date)
			elif invoice.get("posting_date"):
				return (
					getdate(_current_start_date)
					<= getdate(invoice.posting_date)
					<= getdate(_current_end_date)
				)

		return False

	@property
	def current_invoice(self) -> Document | None:
		"""
		Adds property for accessing the current_invoice
		"""
		return self.get_current_invoice()

	def get_current_invoice(self) -> Document | None:
		"""
		Returns the most recent generated invoice.
		"""
		invoice = frappe.get_all(
			self.invoice_document_type,
			{"subscription": self.name, "docstatus": ("<", 2)},
			limit=1,
			order_by="to_date desc",
			pluck="name",
		)

		if invoice:
			return frappe.get_doc(self.invoice_document_type, invoice[0])

	@property
	def invoices(self) -> list[dict]:
		return frappe.get_all(
			self.invoice_document_type,
			filters={"subscription": self.name},
			order_by="from_date asc",
		)

	# //// Neoffice — added together with the `>=` gate above, before the 2026-02-02 history squash
	# //// (root commit e8aaf3e9d7): can_generate_new_invoice() called it, so without it every
	# //// subscription run died on AttributeError. No upstream equivalent.
	# //// It is no longer wired into the invoice gate (2026-09-04): there it only fired on a period
	# //// that had not started, and billed future and trialling subscriptions. Kept as a helper —
	# //// a Server Script or a report may call it — but nothing in the apps does today.
	def is_new_subscription(self) -> bool:
		"""
		Returns True if this subscription has never generated any invoice yet.
		"""
		return not frappe.db.exists(
			self.invoice_document_type,
			{"subscription": self.name, "docstatus": ("<", 2)}
		)

	@staticmethod
	def is_paid(invoice: Document) -> bool:
		"""
		Return `True` if the given invoice is paid
		"""
		return invoice.status == "Paid"

	def has_outstanding_invoice(self) -> int:
		"""
		Returns `True` if the most recent invoice for the `Subscription` is not paid
		"""
		return frappe.db.count(
			self.invoice_document_type,
			{
				"subscription": self.name,
				"docstatus": 1,
				"status": ["!=", "Paid"],
			},
		)

	@frappe.whitelist()
	def cancel_subscription(self) -> None:
		"""
		This sets the subscription as cancelled. It will stop invoices from being generated
		but it will not affect already created invoices.
		"""
		if self.status == "Cancelled":
			frappe.throw(_("subscription is already cancelled."), InvoiceCancelled)

		# //// Neoffice — upstream (unchanged at v15.121.0) bills the consumed part of the current period
		# //// on cancellation unless it was billed up front, but it only exempts "Beginning of the current
		# //// subscription period" although get_items_from_plans above already treats "Days before the
		# //// current subscription period" as prepaid too (is_prepaid=1, no proration). Cancelling an
		# //// Active "Days before" subscription therefore billed the residual window a second time, at
		# //// full plan price (measured: 108.10 CHF for a single day of a 100 CHF/month plan); 318 of the
		# //// fleet's 371 subscriptions use that mode, so both prepaid modes are exempted here. From
		# //// f032a768e2 (2024-09-23, "last updates", no reason recorded) to 2026-09-04 this condition was
		# //// inverted (`status != "Active"`, second half commented out): it produced parasitic full-price
		# //// invoices on non-Active subscriptions instead — tracker #207. To be proposed upstream.
		to_generate_invoice = self.status == "Active" and self.generate_invoice_at not in (
			"Beginning of the current subscription period",
			"Days before the current subscription period",
		)
		self.status = "Cancelled"
		self.cancelation_date = nowdate()

		# //// Neoffice — upstream compares the two dates raw: cancelation_date is the nowdate() string
		# //// just assigned while current_invoice_start is a datetime.date whenever the document was
		# //// loaded from the database (any server-side caller: scripts, NORA tools, the theme's dunning
		# //// test), so "str >= date" raised TypeError there. The desk button never saw it because
		# //// run_doc_method rebuilds the document from the client JSON, where both are strings.
		# //// Neoffice — Frappe 16: upstream now compares the two with getdate() too.
		if to_generate_invoice and getdate(self.cancelation_date) >= getdate(self.current_invoice_start):
			self.generate_invoice(self.current_invoice_start, self.cancelation_date)

		self.save()

	@frappe.whitelist()
	def restart_subscription(self, posting_date: DateTimeLikeObject | None = None) -> None:
		"""
		This sets the subscription as active. The subscription will be made to be like a new
		subscription and the `Subscription` will lose all the history of generated invoices
		it has.
		"""
		if self.status != "Cancelled":
			frappe.throw(_("You cannot restart a Subscription that is not cancelled."), InvoiceNotCancelled)

		self.status = "Active"
		self.cancelation_date = None
		self.update_subscription_period(posting_date or nowdate())
		self.save()

	@frappe.whitelist()
	def force_fetch_subscription_updates(self):
		"""
		Process Subscription and create Invoices even if current date doesn't lie between current_invoice_start and currenct_invoice_end
		It makes use of 'Proces Subscription' to force processing in a specific 'posting_date'
		"""

		# Don't process future subscriptions
		if getdate(nowdate()) < getdate(self.current_invoice_start):
			frappe.msgprint(_("Subscription for Future dates cannot be processed."))
			return

		processing_date = None
		if self.generate_invoice_at == "Beginning of the current subscription period":
			processing_date = self.current_invoice_start
		elif self.generate_invoice_at == "End of the current subscription period":
			processing_date = self.current_invoice_end
		elif self.generate_invoice_at == "Days before the current subscription period":
			processing_date = add_days(self.current_invoice_start, -self.number_of_days)

		self.process(posting_date=processing_date)


def is_prorate() -> int:
	return cint(frappe.db.get_single_value("Subscription Settings", "prorate"))


def get_prorata_factor(
	period_end: DateTimeLikeObject,
	period_start: DateTimeLikeObject,
	is_prepaid: int | None = None,
) -> int | float:
	if is_prepaid:
		return 1

	diff = flt(date_diff(nowdate(), period_start) + 1)
	plan_days = flt(date_diff(period_end, period_start) + 1)
	return diff / plan_days


@frappe.whitelist()
def get_plan_dimensions(
	plan: str, company: str | None = None, party_type: str | None = None
) -> dict[str, str]:
	"""Resolve a plan's accounting dimensions, falling back to the plan item's company defaults."""
	plan_doc = frappe.get_cached_doc("Subscription Plan", plan)

	dimensions = {}
	for dimension in ["cost_center", *get_accounting_dimensions()]:
		value = plan_doc.get(dimension) or get_item_dimension(plan_doc.item, dimension, company, party_type)
		if value:
			dimensions[dimension] = value

	return dimensions


def get_item_dimension(
	item_code: str, dimension: str, company: str | None, party_type: str | None
) -> str | None:
	if not company:
		return None

	item_defaults = get_item_defaults(item_code, company)
	if dimension != "cost_center":
		return item_defaults.get(dimension)

	selling = item_defaults.get("selling_cost_center")
	buying = item_defaults.get("buying_cost_center")
	if party_type == "Supplier":
		return buying or selling
	return selling or buying


def process_all(subscription: list, posting_date: DateTimeLikeObject | None = None) -> None:
	"""
	Task to updates the status of all `Subscription` apart from those that are cancelled
	"""

	for subscription_name in subscription:
		try:
			sub = frappe.get_doc("Subscription", subscription_name)
			sub.process(posting_date)
			if not frappe.in_test:
				frappe.db.commit()
		except frappe.ValidationError:
			frappe.db.rollback()
			sub.log_error("Subscription failed")
			# //// Neoffice — committed here: the rollback of the next failed subscription took this row with it,
			# //// so a night of four failures logged only the last one (neoffice-maintenance#2153).
			frappe.db.commit()
