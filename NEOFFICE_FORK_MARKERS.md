<!-- //// Neoffice — added file (no upstream equivalent). -->

# Neoffice fork markers, `version-16`: files that cannot carry a `//// Neoffice` comment

`version-16` is upstream `version-16` plus our divergence, ported from `version-15` one lot at a time. Every change
carries an inline `//// Neoffice` marker; DocType JSON cannot hold a comment, so it is recorded here. Baseline:
`git diff upstream/version-16 origin/version-16 -- <file>`. The upstream workflows are removed until our own
checks and build are written for this branch.

## Lot 1: shipping rules with multiple constraints

#### `erpnext/accounts/doctype/shipping_rule/shipping_rule.json`
Commits: `5bb3903da1` (2025-03-13 *Advanced Shipping Rule with Multiple Constraints*),
`a50104af31` (2025-04-05 *Fix bug shipping*).
Feature documented in `shipping_rule.py` (marked there).

| fieldname | fieldtype | options | insert_after | notes |
|---|---|---|---|---|
| `taxable_account` | Link | `Item Tax Template` | `account` | description *"If not defined, it will not add tax"* |
| `tax_is_included` | Check | — | `taxable_account` | `default 0`, `depends_on eval:doc.taxable_account ? true : false` |
| `show_constraint_group` | Check | — | `calculate_based_on` | `default 1`, `depends_on eval:doc.calculate_based_on==='Multiple Constraints'` |
| `shipping_rule_conditions_multiple_constraints_section` | Section Break | — | `conditions` | label *Configuration Multiple Constraints*, same `depends_on` |
| `weight_uom` | Link | `UOM` | `…_section` | same `depends_on` |
| `column_break_umar` | Column Break | — | `weight_uom` | |
| `dimensions_uom` | Link | `UOM` | `column_break_umar` | same `depends_on` |
| `section_break_vgym` | Section Break | — | `dimensions_uom` | same `depends_on` |
| `condition_multiple_constraints` | Table | `Shipping Rule Condition Multiple Constraints` | `section_break_vgym` | same `depends_on` |

Modified upstream fields in the same file (kind B):
- `calculate_based_on` (Select) `options`: `Fixed\nNet Total\nNet Weight` → `… \nMultiple Constraints`
- `rule_conditions_section` `depends_on`: `eval:doc.calculate_based_on!=='Fixed'` → `… && doc.calculate_based_on!=='Multiple Constraints'`
- `conditions` `depends_on`: none → `eval:doc.calculate_based_on!=='Fixed' && doc.calculate_based_on!=='Multiple Constraints'`
- top-level: `engine InnoDB`, `naming_rule "By fieldname"`, `sort_field modified`, `links/states/actions []`

#### `erpnext/accounts/doctype/shipping_rule_condition_multiple_constraints/…json` — **added DocType**
Commit `5bb3903da1`. Child table (`istable: 1`), module `Accounts`,
description *"A condition for a Shipping Rule"*. Its `.py` and `__init__.py` are marked in place.

| fieldname | fieldtype | options | flags |
|---|---|---|---|
| `condition_group` | Data | — | `in_list_view 1`, `reqd 1` |
| `constraint_type` | Select | `Weight\nPrice\nLength\nWidth\nHeight` | `in_list_view 1`, `reqd 1` |
| `min_value` | Float | — | `in_list_view 1`, `reqd 1` |
| `max_value` | Float | — | `in_list_view 1`, `reqd 1` |
| `shipping_amount` | Currency | `Company:company:default_currency` | `in_list_view 1`, `reqd 1` |

#### `erpnext/stock/doctype/item/item.json`
Commit `5bb3903da1` — the parcel dimensions the Multiple-Constraints shipping mode packs with.

| fieldname | fieldtype | options | insert_after | depends_on |
|---|---|---|---|---|
| `column_break_nscp` | Column Break | — | `allow_negative_stock` | — |
| `length` | Float | — | `column_break_nscp` | `is_stock_item` |
| `width` | Float | — | `length` | `is_stock_item` |
| `height` | Float | — | `width` | `is_stock_item` |
| `dimensions_uom` | Link | `UOM` | `height` | `is_stock_item` |

Labels: *Length / Width / Height Per Unit*, *Dimensions UOM*.
Modified in the same file (kind B): `item_name.in_list_view 1`, `is_stock_item.in_list_view 1`,
`brand.columns 2 / in_list_view 1 / in_standard_filter 1` (`c698bb59d3`).

> **Not in the JSON but part of the same divergence**: `Purchase Invoice.is_proposed`,
> `Purchase Invoice.supplier_group`, `Sales Invoice / Subscription.customer_reference`,
> `Account.tax_code`, `Item Group.pos_color`, `POS Profile.disable_auto_price` /
> `cloudprnt_printer` / `cloudprnt_printer_name` are **already Custom Fields** — the fork code
> reads them (markers in `purchase_invoice.py`, `subscription.py`, `account.js`,
> `pos_item_selector.js`, `pos_past_order_summary.js`, `pos_payment.js`). They are listed here
> because a fresh site without those fixtures makes that code raise.
