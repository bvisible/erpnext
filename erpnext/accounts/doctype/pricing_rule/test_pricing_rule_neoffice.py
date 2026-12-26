# //// Neoffice — added file (no upstream equivalent).
# Copyright (c) 2026, Neoffice and contributors
# License: GNU General Public License v3. See license.txt

"""An app chooses between the pricing rules of an article (hook `choose_pricing_rules`, `utils.get_pricing_rules`), and between those of the
whole document (hook `choose_transaction_pricing_rules`, `utils.apply_pricing_rule_on_transaction`).

ERPNext keeps the rule of the highest priority, whatever it gives: a customer with a discount of their own paid more than everybody the
day of a promotion."""

import frappe
from frappe.tests.roles import as_role
from frappe.tests.utils import FrappeTestCase, patch_hooks

from erpnext.accounts.doctype.pricing_rule.pricing_rule import get_pricing_rule_for_item
from erpnext.accounts.doctype.pricing_rule.utils import apply_pricing_rule_on_transaction, get_pricing_rules

HOOK = "erpnext.accounts.doctype.pricing_rule.test_pricing_rule_neoffice.the_one_asked_for"
WHOLE = "erpnext.accounts.doctype.pricing_rule.test_pricing_rule_neoffice.half_of_what_the_whole_has"
WANTED = "neoffice_rule_wanted"


def the_one_asked_for(args, doc=None):
	wanted = frappe.flags.get(WANTED)
	return wanted and get_pricing_rules(args, doc, keep=lambda rule: rule.name == wanted)


def half_of_what_the_whole_has(doc, rules):
	if frappe.flags.get(WANTED) == "leave them":
		return None
	return [
		frappe._dict(rule, discount_percentage=0, discount_amount=doc.total * rule.discount_percentage / 200)
		for rule in rules
		if rule.name == frappe.flags.get(WANTED)
	]


class TestAnAppChoosesThePricingRule(FrappeTestCase):
	def setUp(self):
		self.item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Choice {frappe.generate_hash(length=8)}",
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
				"stock_uom": "Nos",
				"is_stock_item": 0,
			}
		).insert(ignore_permissions=True)
		self.company = frappe.db.get_value("Company", {}, "name")
		self.first, self.second = self.a_rule(10, priority=2), self.a_rule(20, priority=1)
		self.addCleanup(frappe.flags.pop, WANTED, None)

	def a_rule(self, percentage, priority):
		return (
			frappe.get_doc(
				{
					"doctype": "Pricing Rule",
					"title": f"_Test {percentage}",
					"apply_on": "Item Code",
					"items": [{"item_code": self.item.name}],
					"selling": 1,
					"company": self.company,
					"currency": frappe.get_cached_value("Company", self.company, "default_currency"),
					"rate_or_discount": "Discount Percentage",
					"discount_percentage": percentage,
					"has_priority": 1,
					"priority": priority,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def chosen(self):
		args = frappe._dict(
			item_code=self.item.name,
			item_group=self.item.item_group,
			company=self.company,
			transaction_type="selling",
			doctype="Sales Invoice",
			currency=frappe.get_cached_value("Company", self.company, "default_currency"),
			price_list_rate=100,
			qty=1,
			stock_qty=1,
			conversion_factor=1,
		)
		return [rule.name for rule in get_pricing_rules(args) or []]

	def test_the_rules_an_app_returns_are_applied_and_none_leaves_the_choice_to_erpnext(self):
		with patch_hooks({"choose_pricing_rules": []}):
			self.assertEqual(self.chosen(), [self.first])
		with patch_hooks({"choose_pricing_rules": [HOOK]}):
			self.assertEqual(self.chosen(), [self.first])
			frappe.flags[WANTED] = self.second
			self.assertEqual(self.chosen(), [self.second])

	def test_what_an_app_leaves_of_the_rules_on_the_whole_document_is_taken_off(self):
		rule = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "_Test whole",
				"apply_on": "Transaction",
				"selling": 1,
				"company": self.company,
				"currency": frappe.get_cached_value("Company", self.company, "default_currency"),
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value(
			"Pricing Rule", {"apply_on": "Transaction", "name": ["!=", rule.name]}, "disable", 1
		)

		def off(hooks, wanted=None):
			frappe.flags[WANTED] = wanted
			invoice = frappe.new_doc("Sales Invoice")
			invoice.update(
				{
					"company": self.company,
					"currency": rule.currency,
					"conversion_rate": 1,
					"plc_conversion_rate": 1,
					"posting_date": frappe.utils.nowdate(),
					"due_date": frappe.utils.nowdate(),
				}
			)
			invoice.append(
				"items", {"item_code": self.item.name, "qty": 1, "rate": 100, "conversion_factor": 1}
			)
			invoice.calculate_taxes_and_totals()
			with patch_hooks({"choose_transaction_pricing_rules": hooks}):
				apply_pricing_rule_on_transaction(invoice)
			return [
				frappe.utils.flt(invoice.discount_amount),
				[row.pricing_rule for row in invoice.pricing_rules],
			]

		self.assertEqual(off([]), [10, [rule.name]])
		self.assertEqual(off([WHOLE], "leave them"), [10, [rule.name]])
		self.assertEqual(off([WHOLE], rule.name), [5, [rule.name]])
		self.assertEqual(off([WHOLE]), [0, []])


class TestARuleThatPricesAnotherArticle(FrappeTestCase):
	"""« A bought, B at a reduced price »: the rule is found on A's row too, and A's answer said B's price. The quotation form wrote it
	on A: an article at 100.00 was saved at 45.00 (neoffice-maintenance#4305)."""

	def setUp(self):
		self.company = frappe.db.get_value("Company", {}, "name")
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.bought, self.reduced = self.an_article(), self.an_article()

	def an_article(self):
		return (
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": f"_Test Other {frappe.generate_hash(length=8)}",
					"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
					"stock_uom": "Nos",
					"is_stock_item": 0,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def a_rule(self, **gives):
		rule = {
			"doctype": "Pricing Rule",
			"title": "_Test other article",
			"apply_on": "Item Code",
			"items": [{"item_code": self.bought}],
			"apply_rule_on_other": "Item Code",
			"other_item_code": self.reduced,
			"min_qty": 1,
			"selling": 1,
			"company": self.company,
			"currency": self.currency,
		}
		return frappe.get_doc({**rule, **gives}).insert(ignore_permissions=True)

	def answers(self):
		"""What the engine says of the article bought, then of the one whose price is reduced, on one quotation."""
		quotation = frappe.new_doc("Quotation")
		quotation.update({"company": self.company, "currency": self.currency})
		for item_code, price in ((self.bought, 100), (self.reduced, 50)):
			row = {"item_code": item_code, "qty": 1, "stock_qty": 1, "conversion_factor": 1}
			quotation.append("items", {**row, "uom": "Nos", "price_list_rate": price, "rate": price})
		return [
			get_pricing_rule_for_item(
				frappe._dict(
					row.as_dict(),
					doctype="Quotation",
					company=self.company,
					currency=self.currency,
					conversion_rate=1,
					transaction_type="selling",
				),
				doc=quotation,
			)
			for row in quotation.items
		]

	def money_of(self, answer):
		fields = ("price_list_rate", "discount_percentage", "discount_amount")
		return {field: answer.get(field) for field in fields if answer.get(field)}

	def test_the_article_bought_keeps_its_own_price_and_the_other_one_has_the_reduced_one(self):
		for gives, expected in (
			({"rate_or_discount": "Rate", "rate": 45}, {"price_list_rate": 45}),
			({"rate_or_discount": "Discount Amount", "discount_amount": 7}, {"discount_amount": 7}),
			(
				{"rate_or_discount": "Discount Percentage", "discount_percentage": 20},
				{"discount_percentage": 20, "discount_amount": 10},
			),
		):
			with self.subTest(gives["rate_or_discount"]):
				rule = self.a_rule(**gives)
				bought, reduced = self.answers()

				self.assertEqual(self.money_of(bought), {})
				self.assertEqual(self.money_of(reduced), expected)
				# the row still names the rule, and tells the form what the other rows are given
				self.assertEqual(frappe.parse_json(bought.pricing_rules), [rule.name])
				given = frappe._dict(frappe.parse_json(bought.price_for_other_items))
				self.assertEqual(given.pricing_rule_for, gives["rate_or_discount"])
				field = frappe.scrub(gives["rate_or_discount"])
				self.assertEqual(given.price_list_rate if field == "rate" else given[field], gives[field])
				self.assertFalse(reduced.get("price_for_other_items"))
				rule.delete()

	def test_a_rule_of_its_own_still_prices_the_article_bought(self):
		self.a_rule(rate_or_discount="Rate", rate=45, apply_multiple_pricing_rules=1)
		self.a_rule(
			rate_or_discount="Discount Percentage",
			discount_percentage=10,
			apply_rule_on_other=None,
			other_item_code=None,
			apply_multiple_pricing_rules=1,
		)
		bought, reduced = self.answers()
		self.assertEqual(self.money_of(bought), {"discount_percentage": 10, "discount_amount": 10})
		self.assertEqual(self.money_of(reduced), {"price_list_rate": 45})


class TestARuleOverSeveralArticlesIsGivenWhenTheServerSaves(FrappeTestCase):
	"""« Three of them, mixed as you like: 10 % off », on a group, a brand or an article with variants. The form of the desk gave it; a
	document whose quantity the server alone changes (the shop's cart, a phone, an app) kept the full price: the row was counted with its
	quantity of before, then the code of the article was looked for in a list of groups."""

	def setUp(self):
		self.company = frappe.db.get_value("Company", {}, "name")
		self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		self.group = frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": f"_Test Mixed {frappe.generate_hash(length=8)}",
				"parent_item_group": frappe.db.get_value("Item Group", {"lft": 1}, "name"),
			}
		).insert(ignore_permissions=True)
		self.brand = frappe.get_doc(
			{"doctype": "Brand", "brand": f"_Test Mixed {frappe.generate_hash(length=8)}"}
		).insert(ignore_permissions=True)
		self.customer = frappe.get_doc(
			{"doctype": "Customer", "customer_name": f"_Test Mixed {frappe.generate_hash(length=8)}"}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.articles = [self.an_article(), self.an_article()]

	def an_article(self, **more):
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_Test Mixed {frappe.generate_hash(length=8)}",
				"item_group": self.group.name,
				"brand": self.brand.name,
				"stock_uom": "Nos",
				"is_stock_item": 0,
				**more,
			}
		).insert(ignore_permissions=True)

	def a_rule(self, apply_on, rows, **more):
		return frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "_Test mixed",
				"apply_on": apply_on,
				**rows,
				"mixed_conditions": 1,
				"min_qty": 3,
				"selling": 1,
				"company": self.company,
				"currency": self.currency,
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
				**more,
			}
		).insert(ignore_permissions=True)

	def rates(self, *others):
		"""The two articles, one each, saved; then the second one twice, saved again: the rates of both savings. `others` stay at one."""
		with as_role("sales_user"):
			quotation = frappe.new_doc("Quotation")
			quotation.update(
				{
					"company": self.company,
					"currency": self.currency,
					"conversion_rate": 1,
					"party_name": self.customer.name,
				}
			)
			for article in (*self.articles, *others):
				row = {"item_code": article.name, "qty": 1, "uom": "Nos", "conversion_factor": 1}
				quotation.append("items", {**row, "price_list_rate": 100, "rate": 100})
			quotation.flags.ignore_mandatory = True
			quotation.insert()
			before = [row.rate for row in quotation.items]
			quotation.items[1].qty = 2
			quotation.save()
		return before, [row.rate for row in quotation.items]

	def test_the_third_article_brings_the_discount_to_every_row_whatever_the_rule_is_on(self):
		for apply_on, rows in (
			("Item Code", {"items": [{"item_code": article.name} for article in self.articles]}),
			("Item Group", {"item_groups": [{"item_group": self.group.name}]}),
			("Brand", {"brands": [{"brand": self.brand.name}]}),
		):
			with self.subTest(apply_on):
				rule = self.a_rule(apply_on, rows)
				self.assertEqual(self.rates(), ([100, 100], [90, 90]))
				rule.db_set("disable", 1)

	def test_the_variants_of_an_article_are_counted_together(self):
		model = self.an_article()
		for article in self.articles:
			article.db_set("variant_of", model.name)
			frappe.clear_document_cache("Item", article.name)
		self.a_rule("Item Code", {"items": [{"item_code": model.name}]})
		self.assertEqual(self.rates(), ([100, 100], [90, 90]))

	def test_an_article_of_another_group_is_neither_counted_nor_discounted(self):
		elsewhere = self.an_article(
			item_group=frappe.db.get_value(
				"Item Group", {"is_group": 0, "name": ["!=", self.group.name]}, "name"
			)
		)
		self.a_rule("Item Group", {"item_groups": [{"item_group": self.group.name}]})
		self.assertEqual(self.rates(elsewhere), ([100, 100, 100], [90, 90, 100]))
