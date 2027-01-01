# //// Neoffice — added file (no upstream equivalent). When a shipping charge falls to 0 our ShippingRule.apply
# //// removes the rows the rule added; it must not take other tax rows whose description merely contains
# //// "port", "multi" or "delivery" (« Taxe d'importation », « Transport »…) (neoffice-maintenance#1769).

from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

MODULE = "erpnext.accounts.doctype.shipping_rule.shipping_rule"


def _row(account_head, description):
	return frappe._dict(account_head=account_head, description=description)


class TestShippingRuleRemovesOnlyItsRows(FrappeTestCase):
	def test_a_free_shipping_removes_the_rules_rows_and_nothing_else(self):
		rule = frappe.new_doc("Shipping Rule")
		rule.label = "Livraison"
		rule.account = "Frais de livraison - T"
		doc = frappe._dict(
			taxes=[
				_row("TVA 8.1% - T", "TVA 8.1%"),
				_row("Frais de livraison - T", "Livraison"),
				_row("TVA 8.1% - T", "Livraison - TVA 8.1% - T (8.1%)"),
				_row("Droits de douane - T", "Taxe d'importation"),
				_row("Frais divers - T", "Transport spécial"),
				_row("Frais divers - T", "Multiplicateur de frais"),
			]
		)
		rules = [frappe._dict(account="Frais de livraison - T", label="Livraison")]
		with mock.patch(f"{MODULE}.frappe.get_all", return_value=rules):
			rule.remove_shipping_charges_from_tax_table(doc)
		self.assertEqual(
			[row.description for row in doc.taxes],
			["TVA 8.1%", "Taxe d'importation", "Transport spécial", "Multiplicateur de frais"],
		)

	def test_the_rows_that_point_at_a_removed_row_keep_a_row_before_them(self):
		"""A tax row set to "On Previous Row Total" of the freight must not be left pointing at a number that is no
		longer before it once the freight is taken out: the document would be refused ("Cannot refer row number
		greater than or equal to current row number")."""
		rule = frappe.new_doc("Shipping Rule")
		rule.label = "Livraison"
		rule.account = "Frais de livraison - T"
		doc = frappe.new_doc("Sales Invoice")
		for description, account, charge_type, row_id in (
			("TVA 8.1%", "TVA 8.1% - T", "On Net Total", None),
			("Livraison", "Frais de livraison - T", "Actual", None),
			("Droits de douane", "Droits de douane - T", "On Previous Row Total", "2"),
			("Frais divers", "Frais divers - T", "On Previous Row Amount", "3"),
		):
			doc.append(
				"taxes",
				{"description": description, "account_head": account, "charge_type": charge_type, "row_id": row_id},
			)
		rules = [frappe._dict(account="Frais de livraison - T", label="Livraison")]
		with mock.patch(f"{MODULE}.frappe.get_all", return_value=rules):
			rule.remove_shipping_charges_from_tax_table(doc)

		self.assertEqual([row.description for row in doc.taxes], ["TVA 8.1%", "Droits de douane", "Frais divers"])
		self.assertEqual([row.idx for row in doc.taxes], [1, 2, 3])
		# the duties pointed at the freight: they now follow the row before it; the other row follows the duties
		self.assertEqual([row.row_id for row in doc.taxes[1:]], ["1", "2"])

	def test_a_fee_booked_on_the_shipping_account_is_not_taken_for_the_freight(self):
		"""A cash-on-delivery fee or a levy booked on the same account as the freight keeps its row."""
		rule = frappe.new_doc("Shipping Rule")
		rule.label = "Livraison"
		rule.account = "Frais de livraison - T"
		doc = frappe._dict(
			taxes=[
				_row("Frais de livraison - T", "Paiement à la livraison"),
				_row("Frais de livraison - T", "Livraison"),
			]
		)
		rules = [frappe._dict(account="Frais de livraison - T", label="Livraison")]
		with mock.patch(f"{MODULE}.frappe.get_all", return_value=rules):
			rule.remove_shipping_charges_from_tax_table(doc)
		self.assertEqual([row.description for row in doc.taxes], ["Paiement à la livraison"])

	def test_a_freight_row_written_under_an_old_label_is_replaced_not_doubled(self):
		rule = frappe.new_doc("Shipping Rule")
		rule.update(
			{
				"label": "Livraison",
				"account": "Frais de livraison - T",
				"cost_center": "Principal - T",
				"shipping_rule_type": "Selling",
				"calculate_based_on": "Fixed",
			}
		)
		doc = frappe.new_doc("Sales Invoice")
		for description, amount in (("Paiement à la livraison", 15), ("Port (ancien libellé)", 10)):
			doc.append(
				"taxes",
				{
					"description": description,
					"account_head": rule.account,
					"charge_type": "Actual",
					"cost_center": rule.cost_center,
					"tax_amount": amount,
				},
			)
		rules = [frappe._dict(account=rule.account, label=rule.label)]
		with mock.patch(f"{MODULE}.frappe.get_all", return_value=rules):
			rule.add_shipping_rule_to_tax_table(doc, 25)
		self.assertEqual(
			[(row.description, row.tax_amount) for row in doc.taxes],
			[("Paiement à la livraison", 15), ("Livraison", 25)],
		)

	def test_on_the_rules_account_only_the_last_row_with_its_label_is_the_freight(self):
		"""A tax template can book a levy under the same label on the same account: upstream touches one row only."""
		rule = frappe.new_doc("Shipping Rule")
		rule.label = "Livraison"
		rule.account = "Frais de livraison - T"
		levy = _row("Frais de livraison - T", "Livraison")
		doc = frappe._dict(taxes=[levy, _row("Frais de livraison - T", "Livraison")])
		rules = [frappe._dict(account=rule.account, label=rule.label)]
		with mock.patch(f"{MODULE}.frappe.get_all", return_value=rules):
			rule.remove_shipping_charges_from_tax_table(doc)
		self.assertEqual(len(doc.taxes), 1)
		self.assertIs(doc.taxes[0], levy)

	def test_the_new_freight_row_keeps_the_custom_fields_of_the_one_it_replaces(self):
		"""Upstream updates the row in place: an app that marks the freight row must find its mark again."""
		rule = frappe.new_doc("Shipping Rule")
		rule.update(
			{
				"label": "Livraison",
				"account": "Frais de livraison - T",
				"cost_center": "Principal - T",
				"shipping_rule_type": "Selling",
				"calculate_based_on": "Fixed",
			}
		)
		doc = frappe.new_doc("Sales Invoice")
		doc.append(
			"taxes",
			{
				"description": "Livraison",
				"account_head": rule.account,
				"charge_type": "Actual",
				"cost_center": rule.cost_center,
				"tax_amount": 10,
				"x_freight_mark": "freight",
			},
		)
		rules = [frappe._dict(account=rule.account, label=rule.label)]
		meta = type(frappe.get_meta("Sales Taxes and Charges"))
		with (
			mock.patch(f"{MODULE}.frappe.get_all", return_value=rules),
			mock.patch.object(meta, "get_custom_fields", return_value=[frappe._dict(fieldname="x_freight_mark")]),
		):
			rule.add_shipping_rule_to_tax_table(doc, 25)
		self.assertEqual([(row.tax_amount, row.get("x_freight_mark")) for row in doc.taxes], [(25, "freight")])

	def write_freight_with_vat(self, doc, amount):
		"""A freight of `amount`, its VAT inside, written by the rule; `x_freight_mark` is a custom field of the rows."""
		rule = frappe.new_doc("Shipping Rule")
		rule.update(
			{
				"label": "Livraison",
				"account": "Frais de livraison - T",
				"cost_center": "Principal - T",
				"shipping_rule_type": "Selling",
				"calculate_based_on": "Fixed",
				"taxable_account": "TVA 8.1 livraison - T",
				"tax_is_included": 1,
			}
		)
		vat = frappe._dict(taxes=[frappe._dict(tax_type="TVA - T", tax_rate=8.1)])
		rules = [frappe._dict(account=rule.account, label=rule.label)]
		meta = type(frappe.get_meta("Sales Taxes and Charges"))
		with (
			mock.patch(f"{MODULE}.frappe.get_all", return_value=rules),
			mock.patch(f"{MODULE}.frappe.get_doc", return_value=vat),
			mock.patch(f"{MODULE}.frappe.get_cached_value", return_value="TVA"),
			mock.patch.object(meta, "get_custom_fields", return_value=[frappe._dict(fieldname="x_freight_mark")]),
		):
			rule.add_shipping_rule_to_tax_table(doc, amount)

	def test_the_new_vat_row_keeps_the_custom_fields_of_the_one_it_replaces(self):
		"""The shop marks each row it wrote: the VAT of a delivery came back without its mark, and was counted twice
		(neoffice-maintenance#4384)."""
		doc = frappe.new_doc("Sales Invoice")
		self.write_freight_with_vat(doc, 100)
		for row in doc.taxes:
			row.set("x_freight_mark", "shop")
		self.write_freight_with_vat(doc, 200)
		self.assertEqual(
			[(row.account_head, flt(row.tax_amount, 2), row.get("x_freight_mark")) for row in doc.taxes],
			[("Frais de livraison - T", 185.01, "shop"), ("TVA - T", 14.99, "shop")],
		)

	def test_a_vat_row_left_without_its_mark_gives_way_to_the_marked_one(self):
		"""A cart saved before #4384 was fixed holds the old VAT row, unmarked, above the one the shop has just written."""
		doc = frappe.new_doc("Sales Invoice")
		self.write_freight_with_vat(doc, 100)
		left, freight = doc.taxes[1], doc.taxes[0]
		doc.taxes[:] = [left, freight]
		freight.set("x_freight_mark", "shop")
		doc.append("taxes", {**left.as_dict(), "name": None, "idx": 3, "x_freight_mark": "shop"})
		self.write_freight_with_vat(doc, 100)
		self.assertEqual(
			[(row.account_head, flt(row.tax_amount, 2), row.get("x_freight_mark")) for row in doc.taxes],
			[("Frais de livraison - T", 92.51, "shop"), ("TVA - T", 7.49, "shop")],
		)
