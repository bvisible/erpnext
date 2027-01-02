<!-- //// Neoffice — added file (no upstream equivalent). -->

# Neoffice fork markers, `version-16`: files that cannot carry a `//// Neoffice` comment

`version-16` is upstream `version-16` plus our divergence, ported from `version-15`. Every change carries an inline
`//// Neoffice` marker, so that `grep -rn "////"` maps the divergence; a file that cannot hold a comment (DocType,
Page and workspace JSON, `.po` catalogues, images) is recorded here. Baseline on this branch:
`git diff upstream/version-16 origin/version-16 -- <file>`. The sections written on `version-15` follow as they were,
with the baselines and commit names they give. The upstream workflows are removed until our own checks and build are
written for this branch.

## Port to version-16 (2026-12-21)

What upstream 16 removed or renamed, and what became of our change there:

- **Form tours** (the 21 under `accounts`, `assets`, `buying`, `selling`, `setup` and `stock`, listed in the inventory
  of v15.123.0 below): removed by upstream, not carried. Ours were re-saves from the desk.
- **Module onboardings** (`accounts`, `assets`, `buying`, `crm`, `manufacturing`, `selling`, `home`, `stock`): removed or
  renamed by upstream, not carried. Our only change was `documentation_url`, a field Frappe 16 no longer has.
- `erpnext/erpnext_integrations/workspace/erpnext_integrations/erpnext_integrations.json`: removed by upstream, not
  carried.
- `erpnext/selling/doctype/customer/test_records.json`: removed by upstream. The currency our mandatory
  `Customer.default_currency` needs is on the same records in `erpnext/tests/utils.py`, which also gives a site without
  a default company one (upstream 16 no longer runs the setup wizard before the tests).
- `erpnext/accounts/workspace/receivables/receivables.json` and `erpnext/accounts/workspace/payables/payables.json`:
  upstream removes both workspaces; ours stay (they are spaces a person is given), and
  `erpnext/patches/v16_0/remove_payables_receivables_workspace.py` (marked in place) deletes neither.
- `erpnext/selling/doctype/customer/customer.json` and `erpnext/buying/doctype/supplier/supplier.json`: the section of the
  primary address and contact, and in it the address, the mobile number and the e-mail, are shown, as on ERPNext 15
  (upstream 16 hides them, `"hidden": 1` on the section and on the three fields). A person picks there the address and
  the contact the documents take, and Neoffice adds to it whether the e-mail is verified.
- `erpnext/manufacturing/workspace/manufacturing/manufacturing.json`: the one of `version-15`. Upstream 16 moved the bills of
  materials, the work orders and the workstations to its module sidebar, which Neoffice does not show, and its file, more
  recent than the site's own workspace, replaced it at the first migrate.
- `"type": "Workspace"` (mandatory in Frappe 16) added to our workspaces: `accounts/workspace/assets`,
  `bank_and_config`, `fiduciary`, `receivables`, `setup/workspace/setup`, `support/workspace/service`, and
  `selling/workspace/selling`, where ours had dropped it.
- **Energy points**: Frappe 16 dropped them, so `setup/default_energy_point_rules.py` and its test are not carried, and
  the contract on that file is taken out of the table below. The five French rule names stay in `fr.po`.

## Lot E1 — erpnext

Editable files of lot E1 (53 source files) are marked in place. This section lists the **JSON**
divergence in the same areas — `accounts/doctype`, `selling/doctype`, `selling/page`,
`stock/doctype`, `projects/doctype`, `stock/page` — with the fieldnames, so the fields can be
converted to Custom Fields / Property Setters (neoffice-maintenance #138).

Three kinds of change appear, and they do **not** convert the same way:

| kind | how to remove it from the fork |
|---|---|
| **A. Added field** — a field upstream does not have | **Custom Field** (fixture) |
| **B. Modified property** of an upstream field (`columns`, `in_list_view`, `label`, `reqd`, `options`…) | **Property Setter** (fixture) |
| **C. Modified top-level DocType property** (`restrict_to_domain`, `read_only`, `permissions`…) | Property Setter, or drop it |

### A. Added fields and added DocTypes — become Custom Fields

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

### B. Modified properties of upstream fields — become Property Setters

#### Status option added (feature, not layout)
- `erpnext/accounts/doctype/purchase_invoice/purchase_invoice.json` — `status` (Select) `options` gains
  `In Payment Run` (`e84ce61bd4`, 2025-11-28). Paired with the `DF.Literal` and `set_status()`
  changes marked in `purchase_invoice.py` and the colour in `purchase_invoice_list.js`.
  Same file, `e8aaf3e9d7` (2026-02-02): `section_break_44.collapsible 1 → 0`;
  `33e5705d01`: `payments_section.depends_on` dropped; `title/due_date/outstanding_amount.in_list_view 1`.

#### Mandatory / label changes
- `erpnext/selling/doctype/customer/customer.json` — `default_currency.reqd → 1` (`1c3c1a2693`, 2023-11-27).
  **This is the fork behaviour** that `Customer.validate` compensates for (marked in `customer.py`,
  fixed by `ecdec25916`). Converting it to a Property Setter must keep that default in step.
- `erpnext/accounts/doctype/subscription/subscription.json` (`f032a768e2`) — `current_invoice_start.label`
  *Current Invoice Start Date* → *Next Invoice Start Date*; `current_invoice_end.label` likewise;
  both `in_list_view 1`.
- `erpnext/projects/doctype/task/task.json` (`f032a768e2`) — `is_group.allow_in_quick_entry 1`,
  `is_template.allow_in_quick_entry 1`. It also carried `description.reqd → 1`, **reverted to
  upstream on 2026-09-04** (#207): upstream lets a Task exist with a title and no body, and making
  the description mandatory refused every quick entry, every scripted insert and every Task created
  from a template that had none. Nothing left to reconcile for that property at the merge.

#### Grid / list layout — the `feat(columns)` series
A single campaign (author *NeoService*, 2026-03-18 → 2026-04-05: `c698bb59d3`, `cf3da8f419`,
`29112ba97d`, `d07483bfa5`, `901fc34b28`, `098c02b1dc`, `790f5661a5`, `af88bb5415`, `f57e231dca`,
`81a102ac4e`, `ae3358153a`, `65df17f92d`; plus `41a38943a2`, `2654f7c1d4`, `e29bd93fed`) applied
the column widths configured on Osiris to the DocType JSON. **Every one of these is `columns` /
`in_list_view` only** — pure Property Setter material, and the largest single source of JSON
conflict at the merge.

| file | fields touched (`columns` / `in_list_view`) |
|---|---|
| `erpnext/accounts/doctype/journal_entry/journal_entry.json` | `title`, `posting_date`, `cheque_no`, `user_remark`, `remark` |
| `erpnext/accounts/doctype/journal_entry_account/journal_entry_account.json` | `account`, `party_type`, `debit_in_account_currency`, `credit_in_account_currency`, `reference_name`, `user_remark` |
| `erpnext/accounts/doctype/journal_entry_template/journal_entry_template.json` | `template_title` |
| `erpnext/accounts/doctype/loyalty_program_collection/loyalty_program_collection.json` | `min_spent` |
| `erpnext/accounts/doctype/mode_of_payment/mode_of_payment.json` | `type` |
| `erpnext/accounts/doctype/payment_entry/payment_entry.json` | `paid_amount` |
| `erpnext/accounts/doctype/payment_term/payment_term.json` | `payment_term_name`, `mode_of_payment` |
| `erpnext/accounts/doctype/purchase_invoice_item/purchase_invoice_item.json` | `item_code`, `description`, `qty`, `uom`, `rate`, `amount`, `item_tax_template`, `expense_account` |
| `erpnext/accounts/doctype/purchase_taxes_and_charges/purchase_taxes_and_charges.json` | `charge_type`, `included_in_print_rate`, `account_head`, `rate` |
| `erpnext/accounts/doctype/sales_invoice/sales_invoice.json` | `title`, `posting_date`, `rounded_total`, `section_break_49` |
| `erpnext/accounts/doctype/sales_invoice_item/sales_invoice_item.json` | `item_code`, `description_section`, `description`, `qty`, `uom`, `price_list_rate`, `discount_percentage`, `discount_amount`, `rate`, `amount`, `warehouse` |
| `erpnext/accounts/doctype/sales_taxes_and_charges/sales_taxes_and_charges.json` | `charge_type`, `account_head`, `included_in_print_rate`, `rate` |
| `erpnext/selling/doctype/quotation/quotation.json` | `title` |
| `erpnext/selling/doctype/quotation_item/quotation_item.json` | `item_code`, `section_break_5`, `description`, `image` (`fetch_from` dropped), `qty`, `uom`, `price_list_rate`, `discount_percentage`, `discount_amount`, `rate`, `amount` |
| `erpnext/selling/doctype/sales_order/sales_order.json` | `customer_name` |
| `erpnext/selling/doctype/sales_order_item/sales_order_item.json` | `item_code`, `delivery_date`, `section_break_5`, `description`, `stock_uom`, `uom`, `price_list_rate`, `discount_percentage`, `discount_amount`, `rate`, `amount`, `warehouse`; top-level `row_format Dynamic` |
| `erpnext/stock/doctype/delivery_note_item/delivery_note_item.json` | `item_code`, `section_break_6`, `description`, `qty`, `uom`, `price_list_rate`, `discount_percentage`, `discount_amount`, `rate`, `amount`, `warehouse` |
| `erpnext/stock/doctype/item_default/item_default.json` | `company`, `default_warehouse`, `default_price_list`, `expense_account`, `income_account` |
| `erpnext/stock/doctype/item_supplier/item_supplier.json` | `supplier`, `supplier_part_no` |
| `erpnext/stock/doctype/item_tax/item_tax.json` | `item_tax_template`, `tax_category`, `valid_from`, `minimum_net_rate`, `maximum_net_rate` |

### C. Top-level DocType properties

- **`restrict_to_domain: "Gestion"`** added to `accounts/doctype/account`,
  `accounts/doctype/journal_entry`, `accounts/doctype/loyalty_point_entry`,
  `projects/doctype/task`, `stock/doctype/stock_ledger_entry`,
  `selling/page/sales_funnel`, `stock/page/stock_balance`,
  `stock/page/warehouse_capacity_summary` (`f032a768e2` / `da71070613`).
  **TO REVIEW**: a Domain named *Gestion* — a French word — gates these doctypes and pages. No
  commit explains it; if the Domain does not exist on a site, upstream hides the doctype.
- `erpnext/accounts/doctype/journal_entry/journal_entry.json`, `loyalty_point_entry/loyalty_point_entry.json` and
  `stock/doctype/stock_ledger_entry.json`: top-level `read_only` is upstream's again (unset), maintenance#2859. The
  fork had set it to 1 (da71070613, no reason given): frappe puts such a doctype in no reader's `can_read`, so
  their readers (Auditor, POSNext Manager, Stock User, the accountants) were sent back to the home page.
- `erpnext/accounts/doctype/loyalty_point_entry/loyalty_point_entry.json` and `stock/doctype/stock_ledger_entry.json`:
  `permissions` rewritten (`da71070613`, 2023-11-15 *updates for v15*; no rationale — **TO REVIEW**,
  a permission change is exactly what must not diverge silently).
- `erpnext/stock/page/warehouse_capacity_summary/warehouse_capacity_summary.json`: `page_name` *Warehouse Capacity Summary* →
  `warehouse-capacity-summary`; `selling/page/sales_funnel.json` and `stock/page/stock_balance.json`:
  `system_page: 0` and a rewritten `creation`.

### Defects found while inventorying

- `erpnext/accounts/doctype/purchase_invoice_item/purchase_invoice_item.json` — `field_order` contains
  `column_break_ulom`, which **has no field definition**. A dangling `field_order` entry; harmless
  today, but it will not survive a strict validation.
- `erpnext/selling/doctype/customer/test_records.json` (`b7c85d6065`, 2026-09-01) is a fixture, not a
  DocType: the test customers were given a currency because `default_currency` is `reqd` on our
  Customer (see above). Version-16: the file is gone, see the port section at the top.

---

## i18n — JSON records whose text was never passed through `_()`

JSON cannot hold a comment, so these two edits are recorded here (the Python / JS / HTML hunks of the same
campaign carry their own inline `//// Neoffice` marker).

- `erpnext/accounts/notification/notification_for_new_fiscal_year/notification_for_new_fiscal_year.json` —
  `subject` was the English text `Notification for new fiscal year {{ doc.name }}`; upstream renders the
  body through `_()` but not the subject, so the e-mail subject stayed English. We wrap the caption in
  `{{ _("Notification for new fiscal year") }}`.
- `erpnext/accounts/print_format/cheque_printing_format/cheque_printing_format.json` — in the `html` value,
  the captions `Prepared By`, `Authorised Signatory`, `Received Payment as Above` and `A/C Payee` were static
  English text; we wrap them in `{{ _("…") }}`. The template also carries a Jinja `{#- //// Neoffice … -#}`
  comment at its start (never rendered).

---

## Auto-marked (fork-markers workflow)

- `erpnext/setup/workspace/setup/setup.json` — removed the "Terminal Setup" link (payment-terminal
  card, pointed at Page `terminal-setup`) — that page has never existed in this repository so the
  link was a dead end since it was introduced by `fe317f8402`; `payment-terminal-wizard`, right
  after it in the same card, already does that job (`e993714031` "fix(workspace): Setup linked to a
  page that has never existed").
- `erpnext/setup/workspace/home/home.json` — reverted the draft-orders count number card and the
  Document Scan shortcut (in place of Videoconference) that `5b2e5a0ab2` had added — Home stays
  sourced from the hub like every other workspace; keeping the JSON change would have given Home
  two sources and a migrate re-import racing the hub sync (`c54de4b231` "Revert \"feat(home): count
  draft orders, Document Scan instead of Videoconference\"").
- `erpnext/buying/print_format/drop_shipping_format/drop_shipping_format.json` — in the `html` value (a Jinja template) each of the 20 printed labels (Purchase Order, Supplier Name, Address, Contact, Mobile No, Date, Customer Name, Customer Address, Customer Contact, Customer Mobile No, Sr, Item Name, Description, Qty, Rate, Amount, Item Code, Total, Grand Total, In Words) is wrapped in `_()`, the value opens with a Jinja `{# //// Neoffice … #}` comment (never rendered), and `modified` is bumped to `2026-10-04 12:00:00` — upstream wrote these labels as static English text, so the print ignored the print language; the values and the Jinja logic are untouched (62ee4e47e1 "fix(i18n): translate buying messages composed or injected before _()").
- `erpnext/accounts/workspace/receivables/receivables.json` — removed the legacy "Import payment entries" links (page `bankimport` of erpnextswiss) from the Quick Access / Menu content and the `links` array — bank files are imported through Mint (Bank Statement Import: CAMT 053/054, CSV, Excel, EBICS), not through the legacy erpnextswiss page, so the links were a dead end for new users (f250b80d1e "fix(workspaces): drop the legacy « Import payment entries » links (page bankimport of erpnextswiss) from Accounting and Receivables"). The page `bankimport` itself is untouched.

---

*Written by the `//// Neoffice` marking campaign, lot E1 (neoffice-maintenance #138).*

### English msgids instead of French source strings (2026-10-04)

House rule: the source text of a translatable string is English; the French lives in the
catalogue and the French screen is unchanged. JSON and `.po` files cannot carry a comment, so
those edits are recorded here (the code edits are marked in place with `//// Neoffice`).

- `erpnext/accounts/workspace/accounting/accounting.json` — the link label `Transaction bancaire` is now `Bank Transaction` (the French is served by the catalogue, same words).
- `erpnext/locale/fr.po` — 2 entries (the VAT-lines button, the POS viewer sign-up button) renamed to their English msgid. The JS and HTML that call them are marked in place.
- Left as they are on purpose: the chart and number-card labels of the Neoffice workspaces (`Paiements du Mois`, `CA du Mois`…) are the names of Dashboard Chart / Number Card records, i.e. data; `Bank transferts` (a mixed-language card break) would change the French screen if corrected; and the POS viewer thank-you title (`www/pos-viewer/index.js`), a French literal on a page that has no JS catalogue, would show English twice.

---

## Merge with upstream v16.64.2 (2026-12-30)

The whole of v16.64.1 → v16.64.2: one fix (material transferred for a work order stays reserved when its source and work in
progress warehouses are the same). No conflict, no data patch, nothing of ours changed by it.

`fork_markers.py check --base v16.64.2` answers 0 unmarked hunks.

## Merge with upstream v16.64.1 (2026-12-25)

The whole of v16.64.0 → v16.64.1, then version-15 with v15.129.5. Settled by hand, beside the workflows below:

- `accounts/deferred_revenue.py`: upstream now runs each company, and each of income and expense, on its own, and logs a
  failure on the Company. Our block for neoffice-maintenance#3438 did the same job and is gone (21 lines). Two marked
  additions are left: the error flag is reset before each run (upstream never resets it, so one failure also mailed for
  every company after it), and a run refused as a whole (a month with no fiscal year) is mailed, not only logged. What
  changes for a person: no draft Process Deferred Accounting is left behind, a new one is made once the cause is fixed.
  `accounts/test_neoffice_deferred_run_continues.py` holds the new behaviour.
- `accounts/doctype/loyalty_program/loyalty_program.py`: upstream moved the product into `get_loyalty_amount`; our
  rounding to the site's `float_precision` moved into it, so the check and the paid amount read the same figure.
- `accounts/doctype/sales_invoice/sales_invoice.py`: upstream books an item in two entries when its discount has an account
  of its own (`for account, amount, base_amount in entries`); our `remarks` is on the row of that loop.
- `public/js/utils/party.js`: both sides added a line at the same place, both are kept.
- `accounts/doctype/dunning/test_dunning.py`: our `as_role` import beside upstream's new one.
- `banking/src/components/features/BankReconciliation/RecordPaymentModalContent.tsx`: upstream reads the party that the bank
  line already carries. The party of a card (`prefill`) comes first, then the rule's, then the line's; its new effect
  asks our `get_party_details` and our right to open the unpaid invoices, as the two other ways into the form do.
- `.github/workflows/`: the workflows version-16 dropped stay dropped, and the new `run-ci-on-label.yml` with them.

version-15 was merged into this branch in the object store with the text of version-16 kept: every upstream fix of
v15.129.5 has its own version-16 form in v16.64.1, except the ones upstream wrote for version-15 only. Our own changes of
this merge were made on both sides by hand.

One data patch, the same as on version-15: `v16_0.recalculate_purchase_receipt_billing_without_receipt_neutral_debit_notes`.

- `erpnext/locale/fr.po`: 60 strings that had no French, appended at the end; `main.pot` stays upstream's.
- `erpnext/accounts/doctype/journal_entry/journal_entry.py`: `create_remarks` says `user_remark` again, as ERPNext 15 does (02.01.2027).
  Every tool that makes an entry fills that field; ERPNext 16 reads `remark` alone. Its message « Note: {0} » is back in `main.pot`,
  `fr.po`, `de.po` and `it.po`. Test: `test_neoffice_what_an_entry_is_for.py`.
- `erpnext/locale/fr.po`: 68 entries where `submit` is the act that makes a document final say « valider », « validé » (01.01.2027), as
  the button and the state do; upstream's French says « soumettre ». At a merge, keep ours when upstream changes one of them.

`fork_markers.py check --base v16.64.1` and `--base <version-16 before> --upstream-base v16.64.1` both answer 0 unmarked
hunks.

## Merge with upstream v15.129.5 (2026-12-25)

The whole of v15.129.0 → v15.129.5 (434 commits). Five files in conflict:

- `accounts/deferred_revenue.py`: upstream now runs each company, and each of income and expense, on its own, and logs a
  failure on the Company. Our block for neoffice-maintenance#3438 did the same job and is gone (21 lines). Two marked
  additions are left: the error flag is reset before each run (upstream never resets it, so one failure also mailed for
  every company after it), and a run refused as a whole (a month with no fiscal year) is mailed, not only logged. What
  changes for a person: no draft Process Deferred Accounting is left behind, a new one is made once the cause is fixed.
  `accounts/test_neoffice_deferred_run_continues.py` holds the new behaviour.
- `accounts/doctype/loyalty_program/loyalty_program.py`: upstream moved the product into `get_loyalty_amount`; our
  rounding to the site's `float_precision` moved into it, so the check and the paid amount read the same figure.
- `accounts/doctype/sales_invoice/sales_invoice.py`: upstream books an item in two entries when its discount has an account
  of its own (`for account, amount, base_amount in entries`); our `remarks` is on the row of that loop.
- `public/js/utils/party.js`: both sides added a line at the same place, both are kept.
- `utilities/bulk_transaction.py`: two comments, both kept.

One data patch, `v16_0.recalculate_purchase_receipt_billing_without_receipt_neutral_debit_notes`: it writes the billed amount,
the percentage billed and the status of the purchase receipts that a debit note with « Update Billed Amount in Purchase
Receipt » off had touched. A site with no such debit note is not written to.

Upstream did not touch `locale/`; the catalogue is completed in the merge:

- `erpnext/locale/main.pot` regenerated (`generate-pot-file`, Babel 2.18), plus, at the end, the 768 entries the extractor
  does not find but `fr.po` translates.
- `erpnext/locale/fr.po`: 275 strings that had no French, appended at the end by `fill_po_in_place.py`. Left empty on purpose:
  what another app of the desk already translates, product names, workspace texts whose msgid is already French.

`fork_markers.py check --base v15.129.5` and `--base <version-15 before> --upstream-base v15.129.5` both answer 0 unmarked
hunks.

## Merge with upstream v15.129.0 (2026-12-11)

Upstream's v15.125.0 → v15.129.0 (2 982 commits: about 76 rights and escaping fixes, 16 data patches). 10 files in
conflict, settled as the merge commit says; recorded here because what was dropped or reshaped no longer shows as a
marker (neoffice-maintenance#2648):

- **Absorbed by upstream, our marker dropped**: `accounts/report/asset_depreciations_and_balances` (the filter value is
  now bound as a query parameter, our GHSA-q65v-fm9p-9vh3 patch), `accounts/party.py` (`get_party_account` annotates
  `party_type`, `party` and `company`), `controllers/buying_controller.py` (the "Success" title goes through `_()`),
  `report/profit_and_loss_statement/test_profit_and_loss_statement.py` (`clear_old_entries()` in `setUp`),
  `controllers/sales_and_purchase_return.py` (upstream added `import json`; the file ends as upstream's does).
- `controllers/selling_controller.py`: upstream no longer passes a title to the internal-transfer alert; ours
  (`title=_("Internal Transfer")`) is dropped with its marker, an alert shows no title.
- `controllers/queries.py` (`get_expense_account`): upstream now asks `frappe.get_list` with `or_filters`, which applies
  the user's permissions. Our widening for a Purchase Invoice Item (every non-group enabled account of the company) is
  carried onto it as a branch before upstream's call (the same `get_list` without `or_filters`), so upstream's call stays as it is. Contract below.
- `accounts/doctype/payment_entry/payment_entry.py`: upstream's `vouchers` variable and our `exclude_proposed=not validate`.
- `accounts/doctype/sales_invoice/test_sales_invoice.py`: our `clear_freezing_date` kept next to upstream's two new helpers.
- `selling/doctype/quotation/quotation_list.js`: our status map is kept (Draft, Invoiced and Cancelled get a colour); the
  labels are read in the context upstream gave them ("Quotation"), so the French of "Open" or "Ordered" follows it.
- Upstream did not touch `locale/` in this release: `fr.po` and `main.pot` stay as they were.

The 16 patches that come with it only touch Custom DocPerm rows (customer group, project, task), Plaid tokens, indexes of
the serial and batch tables, and recalculations of quantities: none reads a Neoffice field. `update_serial_batch_entries`
walks every row of `Serial and Batch Entry` in chunks of 50 000 and logs its progress: on a client with a large stock
history it is the one that takes minutes.

## Merge with upstream v15.125.0 (2026-11-13)

Upstream's hardening release (reports limited to what the user may read, 28 methods moved to POST only or given a
stricter guard, new validations, 13 patches). 14 files in conflict, settled as the merge commit says; recorded here
because what was dropped or reshaped no longer shows as a marker (neoffice-maintenance#2648):

- `erpnext/accounts/doctype/purchase_invoice/purchase_invoice.py`, `sales_invoice.py`: our commented-out entries of
  `ignore_linked_doctypes` (marked "TO REVIEW" since the v15.123.0 merge: inert, and cancelling a paid invoice without
  unlinking its payment is not wanted) are dropped; upstream's "Quality Inspection" is taken.
- `erpnext/stock/doctype/item/item.py`: `add_price(price_list=None, company=None, buying=False)`. Upstream now resolves a
  selling price list (`get_selling_price_list`) and converts the standard rate into its currency; our `buying` keyword
  keeps the buying price list it is given and the purchase price (`buying_standard_rate`, a custom field), converted at
  the buying rate. Test: `erpnext/tests/test_neoffice_merge_15_125.py`.
- `erpnext/accounts/doctype/pos_invoice/pos_invoice.py`: upstream subtracts `Bin.reserved_stock` (Stock Reservation
  Entries) from what the till may sell; we subtract `Bin.reserved_qty` (Sales Orders). A v15 Stock Reservation Entry is
  always made for a Sales Order, so `get_bin_and_reserved_qty` holds the larger of the two, never their sum (the same
  for Product Bundles). Upstream's `is_negative_stock_allowed_in_pos` is kept. Same test file.
- Translations reapplied where upstream moved the code we had translated: `account.py` (`validate_accounts_can_be_merged`),
  `party.py` (`validate_party_account_rows`), `buying_controller.py` (`get_on_hold_or_closed_reference`).

`fork_markers.py check --base v15.125.0 --head <merge> --upstream-base v15.125.0` answers 0 unmarked hunks; both
contracts hold. Upstream did not touch `fr.po` in this release; the catalogue is completed after the merge:

- `erpnext/locale/main.pot` regenerated (`bench generate-pot-file`, Babel 2.18), plus, at the end, the 741 entries the
  extractor no longer finds but `fr.po` translates (strings added by hand or reworded upstream: kept so that the next
  regeneration does not lose them silently).
- `erpnext/locale/fr.po`: 757 strings that had no French (most of them new in 15.125.0) filled through
  `fill_po_in_place.py` (245 in place, 512 appended at the end). Left empty on purpose: product names (Drive, NeoPOS),
  workspace texts whose msgid is already French, and "Progress % for a task must be between 0 and 100." (msgfmt reads
  "% f" as a format directive that no French sentence carries).

## Merge with upstream v15.124.3 (2026-10-30)

Three conflicts, settled as follows (`erpnext/patches.txt` kept both lists). The two others are recorded here because the
code we dropped or moved is no longer visible as a marker:

- `erpnext/accounts/doctype/pricing_rule/utils.py`: upstream fixed the defect our `neoffice-maintenance#744` block fixed
  (a coupon-based transaction rule wiped a discount typed by a user): it no longer resets the field to 0 and removes the
  discount of a coupon that was taken off through its own bookkeeping of the transaction rules
  (`get_transaction_pricing_rules`, `remove_transaction_discount`). Taken as upstream has it: our helper
  `_is_discount_of_removed_coupon` and its branch are deleted, as are the two gift-card bypasses (`Quotation` of type
  Shopping Cart, `Sales Invoice`) that only skipped the reset upstream no longer does. The `POS Invoice` Gift Card branch
  (added 2025-03-25) stays.
- `erpnext/stock/doctype/item/item.js`: upstream rebuilt the "Select Attribute Values" dialog around one searchable
  `MultiSelectPills` per attribute (numeric ranges are no longer enumerated). Upstream's dialog is the frame; our four
  additions are re-applied on it, marked in place: the "Manage Stock" checkbox (functional: read by
  `controllers/item_variant.py`), the already-created variants (count line, plus an "already created" hint on the
  suggestions of values that have a variant), and a "Select all / Deselect all" link per attribute with at most 300
  values. The column-index walking (`i === 0 || i === 1`) and the heading-to-attribute mapping we added to
  `get_selected_attributes()` are gone: upstream reads the values by attribute row, which fixes what that mapping worked
  around (translated headings posted as attribute names).

`fork_markers.py check --base v15.124.3 --head HEAD --upstream-base v15.124.3` answers 0 unmarked hunks.
No catalogue (`.po`) or JSON divergence changed with this merge.

## Merge with upstream v15.124.1 (2026-10-22)

`fork_markers.py check --base v15.124.1 --head HEAD --upstream-base v15.124.1` answers 0 unmarked hunks.
Nothing is added to the list below, except what the merge settled in files that cannot carry a comment:

- `erpnext/locale/fr.po`, `erpnext/locale/main.pot`: upstream migrated its CSV catalogues to PO (`ba0f3c68f3`), so
  both sides added the file. Upstream's text is the frame (header, order, new strings); our French wins wherever
  it is not empty and differs (1 980 entries: « société », Neoffice's wording), upstream's wins where ours is
  empty (8), and the 768 entries only we have stay at the end. No HTML entity in any msgstr.
- `erpnext/translations/*.csv`: deleted by upstream, `fr.csv` included (it was the only one we had touched, by one
  entry which the PO already carries).
- `erpnext/selling/doctype/sales_order_item/sales_order_item.json`: upstream's file (new field
  `mapped_additional_discount_amount`) with our column / list view properties reapplied by property, and `row_format`.

## Merge with upstream v15.123.0 — the files without comment syntax that were never listed (2026-10-20)

Inventoried at the merge of upstream `version-15` v15.123.0 (`e864addb6c`), when `fork_markers.py check
--base e864addb6c --head HEAD --upstream-base e864addb6c` was taken to 0 for the first time. Each entry says
what differs from upstream v15.123.0 and which of our commits did it. Most come from `f032a768e2` ("last
updates", 2024-09-23) and `da71070613` ("updates for v15", 2023-11-15), which give no reason beyond their
subject: the Neoffice workspaces (icons, charts, number cards, links, `restrict_to_domain: "Gestion"`), the
form tours re-saved from the desk, the module onboardings pointed at `neoffice.io/help`, and the column
layout of child tables. They are listed so that the next merge sees them, not because each is still wanted:
the workspaces are synced from the hub, and a JSON change that the hub overrides is a candidate for removal.

- `erpnext/accounts/doctype/account/account.json` — restrict_to_domain null→"Gestion". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/doctype/shipping_rule_condition_multiple_constraints/shipping_rule_condition_multiple_constraints.json` — added file (no upstream equivalent). Commits: 5bb3903da1 (2025-03-13, "Advanced Shipping Rule with Multiple Constraints (Dimensions, Weight, ").
- `erpnext/accounts/form_tour/accounts_settings/accounts_settings.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/form_tour/purchase_invoice/purchase_invoice.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/form_tour/sales_invoice/sales_invoice.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/form_tour/sales_taxes_and_charges_template/sales_taxes_and_charges_template.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/module_onboarding/accounts/accounts.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/accounts/property_setter/journal_entry_template_accounts_hidden/journal_entry_template_accounts_hidden.json` — added file (no upstream equivalent). Commits: fdba5ee235 (2026-02-22, "fix: Cacher le champ 'Écritures Comptables' dans Journal Entry Templat").
- `erpnext/accounts/workspace/assets/assets.json` — added file (no upstream equivalent). Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,").
- `erpnext/accounts/workspace/bank_and_config/bank_and_config.json` — added file (no upstream equivalent). Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,").
- `erpnext/accounts/workspace/fiduciary/fiduciary.json` — added file (no upstream equivalent). Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,").
- `erpnext/accounts/workspace/financial_reports/financial_reports.json` — charts +Evolution Paiements; content (layout) edited; icon "file"→"lucide-trending-up"; links +General Ledgers, VAT Reports, VAT Declaration, VAT reconciliation, VAT Report, Sales Partner… −Ledgers, UAE VAT 201; number_cards +Paiements du Mois, Paiements Annuels, Ecritures Comptables, Créances Ouvertes, Dettes Ouvertes; parent_page "Accounting"→null; sequence_id 5.0→6.0. Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,").
- `erpnext/assets/form_tour/asset/asset.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/assets/form_tour/asset_category/asset_category.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/assets/module_onboarding/assets/assets.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/assets/workspace/assets/assets.json` — charts −Asset Value Analytics; content (layout) edited; restrict_to_domain ""→"Gestion". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/buying/doctype/purchase_order_item/purchase_order_item.json` — `item_code`: columns 2→1; `schedule_date`: columns 2→1; `description`: columns null→2; in_list_view null→1; `rate`: columns 2→1; `amount`: columns 2→1; `warehouse`: columns null→1; `item_tax_template`: columns null→1; in_list_view null→1. Commits: 71aba4c309 (2026-03-19, "feat(columns): update Purchase Order Item column config from Osiris UI"); e513c024eb (2023-11-01, "Update purchase_order_item.json").
- `erpnext/buying/form_tour/buying_settings/buying_settings.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/buying/form_tour/purchase_order/purchase_order.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/buying/module_onboarding/buying/buying.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/buying/workspace/buying/buying.json` — charts +Evolution Achats, Top 10 Fournisseurs par Achats −Purchase Order Trends; content (layout) edited; icon "buying"→"lucide-shopping-cart"; indicator_color null→"green"; links +Suppliers, Documents, Purchase Receipt, Expenses Receipt −Buying, Material Request, Items & Pricing, Item, Item Price, Price List…; number_cards +Achats du Mois, Achats Annuels, Fournisseurs Actifs, Factures Fournisseurs Impayées; parent_page ""→null; quick_lists +Open Purchase Order, Open Purchase Invoice; restrict_to_domain ""→"Gestion"; sequence_id 5.0→11.0; shortcuts +Supplier, Purchase Invoice, Purchase Receipt −Learn Procurement. Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,"); f032a768e2 (2024-09-23, "last updates").
- `erpnext/crm/module_onboarding/crm/crm.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/crm/workspace/crm/crm.json` — charts −Territory Wise Sales; content (layout) edited; links −Reports, Lead Details, Sales Pipeline Analytics, Opportunity Summary by Sales Stage, Sales Funnel, Prospects Engaged But Not Converted…; restrict_to_domain ""→"Gestion"; sequence_id 17.0→24.0; shortcuts −Lead, Opportunity, Customer, Sales Analytics, Dashboard. Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/erpnext_integrations/workspace/erpnext_integrations/erpnext_integrations.json` — content (layout) edited; restrict_to_domain ""→"Gestion"; sequence_id 21.0→65.0; shortcuts −Browse Apps. Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/manufacturing/doctype/blanket_order_item/blanket_order_item.json` — `item_name`: in_list_view null→1. Commits: a7f1f49d45 (2023-11-01, "Update blanket_order_item.json").
- `erpnext/manufacturing/module_onboarding/manufacturing/manufacturing.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/manufacturing/workspace/manufacturing/manufacturing.json` — parent_page ""→"Stock"; restrict_to_domain ""→"Manufacturing". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/projects/workspace/projects/projects.json` — charts −Open Projects; content (layout) edited; links −Projects, Project, Task, Project Template, Project Type, Project Update…; restrict_to_domain ""→"Gestion". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/public/images/erpnext-logo-blue.png` — the Neoffice logo in place of ERPNext's (the desk, the apps screen and the login page show our brand). Commits: 87c0015127 (2025-03-17, "Change icon").
- `erpnext/public/images/erpnext-logo.png` — the Neoffice logo in place of ERPNext's (the desk, the apps screen and the login page show our brand). Commits: 87c0015127 (2025-03-17, "Change icon").
- `erpnext/public/js/point-of-sale.bundle.js` — the same eight imports in another order (pos_controller.js first, pos_payment.js last); the reason is written in the file itself, whose `.bundle.js` extension the check classes as having no comments. Commits: da71070613 (2023-11-15, "updates for v15"); a5f79d75b3 (2025-02-26, "update neov2").
- `erpnext/quality_management/workspace/quality/quality.json` — content (layout) edited; links −Goal and Procedure, Quality Goal, Quality Procedure, Tree of Procedures, Feedback, Quality Feedback…; parent_page ""→"CRM"; restrict_to_domain ""→"Gestion"; sequence_id 9.0→28.0; shortcuts −Quality Goal, Quality Procedure, Quality Inspection, Quality Review, Quality Action, Non Conformance. Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/form_tour/customer/customer.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/form_tour/quotation/quotation.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/form_tour/sales_order/sales_order.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/form_tour/selling_settings/selling_settings.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/module_onboarding/selling/selling.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/selling/page/sales_funnel/sales_funnel.json` — restrict_to_domain null→"Gestion"; system_page null→0. Commits: da71070613 (2023-11-15, "updates for v15").
- `erpnext/selling/workspace/selling/selling.json` — charts +Evolution CA (Ventes), Pipeline Devis par Statut, Top 10 Clients par CA, CA par Categorie −Sales Order Trends; content (layout) edited; icon "sell"→"lucide-tag"; idx 0→5; indicator_color null→"green"; links +Terms and Conditions, Payment Terms Template, Payment Term, Mode of Payment, Sales Partner Type, Documents… −Selling, Blanket Order, Items and Pricing, Item Price, Price List, Item Group…; number_cards +CA du Mois, CA Annuel, Panier Moyen, Clients Actifs, Devis en Cours, Commandes en Cours; parent_page ""→null; restrict_to_domain ""→"Gestion"; sequence_id 6.0→1.0; shortcuts +Sales Invoice, Subscription, Quotation, Delivery Note, To Do −Learn Sales Management, Sales Analytics; type "Workspace"→null. Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,"); a5f79d75b3 (2025-02-26, "update neov2"); f032a768e2 (2024-09-23, "last updates").
- `erpnext/setup/doctype/company/company.json` — `enable_perpetual_inventory`: hidden null→1; `enable_provisional_accounting_for_non_stock_items`: hidden null→1. Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/setup/form_tour/company/company.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/setup/module_onboarding/home/home.json` — documentation_url "https://docs.erpnext.com/docs/v14/us…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/setup/workspace/erpnext_settings/erpnext_settings.json` — links −Import Data, Export Data, Bulk Update, Download Backups, Deleted Documents, Email / Notifications…; restrict_to_domain ""→"Gestion"; sequence_id 19.0→64.0; shortcuts −Print Settings, System Settings, Accounts Settings, Global Defaults, Stock Settings, Selling Settings…. Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/doctype/serial_and_batch_entry/serial_and_batch_entry.json` — `serial_no`: in_global_search null→1; `batch_no`: in_global_search null→1. Commits: da71070613 (2023-11-15, "updates for v15").
- `erpnext/stock/doctype/stock_ledger_entry/stock_ledger_entry.json` — permissions [{"export": 1, "print": 1, "read": 1,…→[{"export": 1, "print": 1, "read": 1,…; restrict_to_domain null→"Gestion". Commits: da71070613 (2023-11-15, "updates for v15").
- `erpnext/stock/form_tour/item/item.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/item_general/item_general.json` — list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/material_request/material_request.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/purchase_receipt/purchase_receipt.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/stock_entry/stock_entry.json` — first_document null→0; include_name_field null→0; list_name null→"List"; new_document_form null→0; steps (edited); track_steps null→0; ui_tour null→0; view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/stock_reconciliation/stock_reconciliation.json` — view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/stock_settings/stock_settings.json` — view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/form_tour/warehouse/warehouse.json` — view_name null→"Workspaces". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/module_onboarding/stock/stock.json` — documentation_url "https://docs.erpnext.com/docs/user/m…→"neoffice.io/help". Commits: f032a768e2 (2024-09-23, "last updates").
- `erpnext/stock/page/stock_balance/stock_balance.json` — restrict_to_domain null→"Gestion"; system_page null→0. Commits: da71070613 (2023-11-15, "updates for v15").
- `erpnext/stock/workspace/stock/stock.json` — charts +Evolution Mouvements Stock −Warehouse wise Stock Value; content (layout) edited; icon "stock"→"lucide-warehouse"; idx 0→1; indicator_color null→"green"; links +Traceability, Alcohol Type, Warehouses & Catalogs, Inventory Dimension, Supplier Catalog, Supplier Catalog Log… −Customs Tariff Number, Settings, Stock Settings, Unit of Measure (UOM), Item Variant Settings, Item Attribute…; number_cards +Mouvements Stock Mois, Valeur Mouvements Année, Livraisons du Mois, Articles en Stock −Total Warehouses, Total Stock Value, Total Active Items; parent_page ""→null; restrict_to_domain ""→"Gestion"; sequence_id 7.0→10.0; shortcuts +Brand, Item Group −Learn Inventory Management. Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,"); f032a768e2 (2024-09-23, "last updates").
- `erpnext/support/workspace/service/service.json` — added file (no upstream equivalent). Commits: fe317f8402 (2026-06-12, "feat(workspaces): Neoffice workspace layouts — Quick Access shortcuts,").
- `erpnext/support/workspace/support/support.json` — content (layout) edited; indicator_color null→""; links −Issues, Issue, Issue Type, Issue Priority, Maintenance, Maintenance Schedule…; parent_page ""→"Selling"; restrict_to_domain ""→"Gestion"; sequence_id 12.0→10.0; shortcuts −Issue, Maintenance Visit, Service Level Agreement. Commits: f032a768e2 (2024-09-23, "last updates").

## Phrases said of one doctype (2026-11-03)

- `erpnext/locale/fr.po` — 5 entries added at the end under `msgctxt "Dunning"` (« Nouvelle relance », « Créez votre
  première relance », « Créer une nouvelle relance », « Vous n'avez pas encore créé de relance », « Voir toutes les
  relances »), with a `# //// Neoffice` comment. Our frappe fork (`translate.js`) asks for "New {0}", "Create your first
  {0}", "Create a new {0}", "You haven't created a {0} yet" and "View all {0}" with the doctype's name as the context
  first, so a catalogue can say the whole phrase of one doctype: French cannot build « Nouvelle relance » from
  « Nouveau(elle) {0} » and a label (neoffice-maintenance#2161). The msgstr carries no `{0}` on purpose.

## Contracts — what upstream must not bring back (2026-11-09)

A marker explains a removal; it does not stop the next upstream merge from putting the same rule back, in another
file or another form, with no conflict. Each row below is a decision that a machine checks on every push
(`scripts/fork_contracts.py` of bvisible/neoffice-ci, run by the fork-markers workflow): `absent` = no matching file may
contain the pattern, `present` = every matching file must. A red run means upstream undid a decision: remove the change
again (marked), or, if the decision itself has changed, edit the row and say why. Never delete a row to get green.

| Contract | Rule | Pattern | Why |
| --- | --- | --- | --- |
| `erpnext/stock/doctype/item/item.js` | absent | `set_query\(\s*"item_group"` | #2398: upstream limits the Item form to leaf item groups; our items sit under parent groups (Products, Services...), so the form stopped offering them. Parent groups stay selectable. |
| `erpnext/stock/doctype/item/item.json` | absent | `"link_filters":\s*"\[\[\\"Item Group\\"` | #2398: the same restriction, as upstream first wrote it (merge of 2026-10-20), in the DocType JSON. |
| `erpnext/stock/doctype/delivery_trip/delivery_trip.py` | present | `NEOFFICE_CLOSED_STOPS = \("Failed", "Skipped"\)` | #2832: upstream v15.125 refuses a delivery note on two rounds that are not cancelled; our logistics keeps the stop of a failed or freed delivery on its round as history and hands the note to a new round. The stops it closed are named here. |
| `erpnext/stock/doctype/delivery_trip/delivery_trip.py` | present | `\.notin\(NEOFFICE_CLOSED_STOPS\)` | #2832: the same, where the rule reads them: a stop our logistics closed no longer holds its note; any other stop still does, as upstream. |
| `erpnext/buying/doctype/supplier/supplier.py` | present | `if not self\.is_new\(\) and not self\.has_value_changed\("supplier_group"\)` | #2648: upstream v15.125.0 refuses a group-type Supplier Group at every save; most of our suppliers sit in the root, so the check applies to a new supplier or a changed group only, as for the customer. |
| `erpnext/accounts/doctype/shipping_rule/shipping_rule.py` | present | `_\(shipping_country\)` | #1466: a shipping rule kept to some countries refuses an address of another one; the message names that country in the user's language (Country is a translated doctype), where upstream gave its English name in a French sentence. |
| `erpnext/locale/fr.po` | present | `msgstr "À la création : \{0\}"` | #2837: the name of a default energy point rule; upstream's French (from the collaborative translation) was a calque (« Sur Client Creation », « Envoi de commande client »), and a merge of its catalogue would bring it back with no conflict. Our theme's patch renames the rules of a French site to these names. |
| `erpnext/locale/fr.po` | present | `msgstr "À la conversion d'une opportunité"` | #2837: the name of a default energy point rule; upstream's French (from the collaborative translation) was a calque (« Sur Client Creation », « Envoi de commande client »), and a merge of its catalogue would bring it back with no conflict. Our theme's patch renames the rules of a French site to these names. |
| `erpnext/locale/fr.po` | present | `msgstr "À la validation d'une commande client"` | #2837: the name of a default energy point rule; upstream's French (from the collaborative translation) was a calque (« Sur Client Creation », « Envoi de commande client »), and a merge of its catalogue would bring it back with no conflict. Our theme's patch renames the rules of a French site to these names. |
| `erpnext/locale/fr.po` | present | `msgstr "À la validation d'une commande fournisseur"` | #2837: the name of a default energy point rule; upstream's French (from the collaborative translation) was a calque (« Sur Client Creation », « Envoi de commande client »), and a merge of its catalogue would bring it back with no conflict. Our theme's patch renames the rules of a French site to these names. |
| `erpnext/locale/fr.po` | present | `msgstr "À l'achèvement d'une tâche"` | #2837: the name of a default energy point rule; upstream's French (from the collaborative translation) was a calque (« Sur Client Creation », « Envoi de commande client »), and a merge of its catalogue would bring it back with no conflict. Our theme's patch renames the rules of a French site to these names. |
| `erpnext/controllers/queries.py` | present | `reference_doctype"\) == "Purchase Invoice Item"` | #2648: upstream v15.129.0 offers a purchase invoice row only Profit and Loss accounts and a few account types; a Swiss purchase invoice books to balance-sheet accounts too (asset purchases, prepayments), so for that row every non-group enabled account is offered. |
| `erpnext/selling/doctype/quotation/quotation_list.js` | present | `const status_colors = \{` | 40468858e1: upstream's list indicator is an if/else chain over five statuses and shows nothing for Draft, Cancelled or Invoiced (the status our flow sets once a quotation is billed); ours is a map that colours them all. |
| `erpnext/accounts/doctype/payment_entry/payment_entry.py` | present | `exclude_proposed=not validate` | Re-reading the outstanding of references a Payment Entry already carries must not hide the invoices of a payment run: a Payment Entry made by a Payment Proposal died on "has already been fully paid" (#2648). |
| `erpnext/accounts/doctype/bank_statement_import_log/bank_statement_import_log.json` | present | `"role": "Accounts User"` | The imported statements of the bank screen are for the accountants. Upstream gives them to System Manager alone, a role no client account holds here: the import page showed an error to every accountant. |
| `banking/index.html` | present | `frappe\.boot\['__messages'\]` | The words of the bank screen come from the dictionary our Frappe puts in the boot. Upstream asks `get_boot_translations` for them, which our Frappe does not have: the screen was in English. |
| `banking/src/index.css` | present | `@import "\./neoffice\.css";` | The look of our desk on the bank screen: one import, everything else is in `neoffice.css`. |
| `banking/src/components/features/BankReconciliation/utils.ts` | present | `neofficeApi\('bank_reconciliation\.reconcile_vouchers'\)` | The « Reconcile » button calls our method, which asks what becomes of the difference when the voucher says more than the bank line, then calls ERPNext's. Upstream's own method allocates the smaller of the two sums: the line was closed and the rest stayed open on the payment without a word. |
| `banking/src/components/features/BankReconciliation/RecordPaymentModalContent.tsx` | absent | `bank_reconciliation_tool\.create_(bulk_)?payment_entry_and_reconcile` | The window of a payment books through our methods: they are ERPNext's own, but for an employee. ERPNext asks for the right on the party (frappe/erpnext#59360), and our access rules keep the file of an employee from the accountant who pays them. |
| `banking/src/components/features/BankReconciliation/**/*.ts*` | absent | `payment_entry\.payment_entry\.get_party_details` | The account of a party is asked of our method, for the same reason: the window filled by a rule that names an employee was refused to the accountant. |

## The country a shipping rule refuses is named in the user's language (2026-11-17)

- `erpnext/accounts/doctype/shipping_rule/shipping_rule.py` — `validate_countries` formats its refusal with `_(shipping_country)`
  (marked in place): upstream put the Country's English name (« Germany ») in the French sentence, and Country is a translated
  doctype. Test: `TestTheCountryOfARefusalIsInTheUsersLanguage` in `test_neoffice_shipping_rule_stays_on_the_document.py`. The
  contract row above keeps it (neoffice-maintenance#1466, point 4).

## A dunning that has a fee but no Income Account says what is missing (2026-11-09)

- `erpnext/locale/fr.po` and `erpnext/locale/main.pot` — 3 entries added at the end (« Compte de Produits manquant » and
  the two sentences that tell a person to set the Income Account on the Dunning Type, with a link, or in the Accounting
  Details section when the dunning has no type), with a `# //// Neoffice` comment in `fr.po`. They belong to the message
  raised by `Dunning.before_submit` (`erpnext/accounts/doctype/dunning/dunning.py`, marked in place): upstream stops with
  a bare « Income Account is required… » and no way forward, while the account is only ever set on the Dunning Type
  (the field of the dunning is copied from it, and Frappe does not copy it again while a document is being submitted).

## « Contra Entry » is a transfer, not a reversal (2026-11-09)

- `erpnext/locale/fr.po` — the msgstr of `Contra Entry` (the Journal Entry's type, also in the Journal Entry Template) is
  « Transfert interne » instead of upstream's « Contre-passation », with a `# //// Neoffice` comment above the entry.
  Upstream's word is a reversal; the entry moves money between two of the company's own bank and cash accounts, and the
  French screen led a person to think it cancelled something (neoffice-maintenance#2421). Keep our msgstr at the next
  merge.

## « Appliquer sur » in sentence case (2026-11-11)

- `erpnext/locale/fr.po` — the msgstr of `Apply On` (a field of Pricing Rule, Promotional Scheme and Service Level Agreement) is « Appliquer sur » instead of
  upstream's « Appliquer Sur », with a `# //// Neoffice` comment above the entry (neoffice-maintenance#2501). Keep our
  msgstr at the next merge.

## A supplier already in a group-type Supplier Group still saves (2026-11-13)

- `erpnext/buying/doctype/supplier/supplier.py`, `validate_supplier_group` (marked in place): upstream v15.125.0 (merged
  at `494dd1ed`) refuses a group-type Supplier Group at every save of a supplier. Most suppliers of our instances sit in
  the root "All Supplier Groups", the default of Buying Settings (on our working instance 179 of 251): an IBAN or a phone
  number could no longer be saved on them, and the purchase invoice of a scan that brings a new IBAN failed with it. As
  for the customer (`customer.py`, `validate_customer_group`), the check applies to a new supplier or a changed group
  (neoffice-maintenance#2648); the contract above keeps it. Drop it when the fleet's suppliers are moved to a non-group
  Supplier Group.
- `erpnext/buying/doctype/supplier/test_supplier_group_on_save.py` — added file: a supplier already in a group-type group
  saves, a new one or a group changed to one is refused.

## The default energy point rules are named in French (2026-11-18)

- `erpnext/locale/fr.po` — the msgstr of the five names of the default energy point rules (`On {0} Creation`,
  `On Converting Opportunity`, `On Sales Order Submission`, `On Purchase Order Submission`, `On Task Completion`) are
  « À la création : {0} », « À la conversion d'une opportunité », « À la validation d'une commande client », « À la
  validation d'une commande fournisseur », « À l'achèvement d'une tâche », with a `# //// Neoffice` comment above each
  entry. Upstream's were calques (« Sur Client Creation », « Sur l'opportunité de conversion », « Envoi de commande
  client ») (neoffice-maintenance#2837). The contract rows above keep them at
  the next merge of upstream's catalogue.
- `erpnext/setup/default_energy_point_rules.py` — `get_default_energy_point_rules` formats « On {0} Creation » with
  `_(doctype)` (marked in place): upstream used the doctype's English name, so a rule made in French read « … Item ».
  Test: `erpnext/setup/test_neoffice_energy_point_rule_names.py` (added file). The theme's patch
  `default_energy_point_rules_in_the_sites_language` reads the names from this function, in English and in French, and
  renames the rules a French site still has under their English name.

## « Ignorer la règle de prix » (2026-12-15)

- `erpnext/locale/fr.po` — the msgstr of `Ignore Pricing Rule` (a check box of the sales and purchase documents, the
  Pick List and the POS Profile) is « Ignorer la règle de prix » instead of upstream's « Ignorez Règle de Prix » (an
  imperative, English title case), with a `# //// Neoffice` comment above the entry. The check box now stands in the row
  of the bar code above the lines of a document, where it is read at each entry. Keep our msgstr at the next merge.
- `erpnext/locale/fr.po` and `main.pot` — two entries appended for the Shipping Rule's refusal of a unit with no
  conversion factor (`shipping_rule.py`, marked in place). Keep them at the next merge.

## The bank screen of ERPNext 16 wears our desk (2026-12-22)

`banking/` (served on `/banking`) replaces our Mint screens on version-16: our screens are merged into it, our server code
stays in our app. This first step touches what every page shares; each change is marked in place.

- `banking/index.html`, `erpnext/www/banking.py`: the dictionary is read from the boot; light or dark is set before anything
  is drawn; framed in a tab of the desk (`/banking?embed=1`), the page takes the boot of the desk around it.
- Added files: `banking/src/neoffice.css` (our values for upstream's colour ramps, our font), `banking/src/components/NeoCockpitBridge.tsx`
  (our menu, served by neoffice_theme), `banking/src/lib/colorMode.ts`, `banking/src/lib/embedded.ts`, `banking/src/lib/deskBridge.tsx`
  (the last two come from our Mint), `erpnext/tests/test_neoffice_banking_screen.py`.
- `banking/src/components/features/BankReconciliation/BankReconciliationStatement.tsx`: the three balances above the statement are
  read by their place in the report. Upstream looks for their English names: they read 0.00 in every other language.
- `erpnext/accounts/doctype/bank_statement_import_log/bank_statement_import_log.json`: read, write, create and delete for
  Accounts Manager and Accounts User (contract above).
- Words upstream writes in English outside the dictionary now go through it, in the files marked « written in English outside the
  dictionary upstream »; the names of documents (« Customer ») and the months of the dates follow the language of the person
  (`LinkFieldCombobox.tsx`, `PartyTypeDropdown.tsx`, `banking/src/lib/date.ts`); `erpnext/locale/fr.po` gains the one sentence it lacked.
- `banking/src/components/ui/theme-provider.tsx`, `dialog.tsx`, `banking/src/App.tsx`, `pages/BankReconciliation.tsx`, `Preferences.tsx`: light or
  dark is the desk's own setting, a window opened inside a frame takes the whole screen, the tabs and the lists hold French words.
- Second step (2026-12-23), the measures of our former bank screen: `banking/src/neoffice.css` holds them all (buttons, fields, tabs, cards,
  windows, the hand cursor, the two colours of money, dark and phone). It is not in a cascade layer, so it wins over upstream's
  utility classes: a class added upstream that seems to do nothing is overruled there. A button or a field is aimed at by its
  `data-variant` / `data-size`, never by its `data-slot`, which a trigger around it replaces.
  Components changed in place: `AccountsDropdown.tsx`, `LinkFieldCombobox.tsx`, `BankEntryModalContent.tsx`, `BankTransactionList.tsx`,
  `MatchAndReconcile.tsx`, `MatchFilters.tsx`, `Settings.tsx`, `SettingsDialogContent.tsx`, `ui/dialog.tsx`, `ui/file-dropzone.tsx`,
  `pages/BankReconciliation.tsx`. Added: `banking/src/components/ui/scroll-cue.tsx`.
- Third step (2026-12-23), a payment that says more than the bank line is not matched at the click: the person says whether the rest comes in
  another transfer or is booked. Added: `banking/src/components/features/BankReconciliation/VoucherDifferenceModal.tsx`. Changed:
  `MatchAndReconcile.tsx`, `BankReconciliation/utils.ts` (contract above), `ActionLogDialogBody.tsx`. The rule itself is in our app
  (`mint.apis.bank_reconciliation.reconcile_vouchers`): the two are deployed together. On the card of the invoices of a line, the slip
  of an invoice paid already is named (`LineInvoicesCard.tsx`, `types.ts`).
- Fourth step (2026-12-23). An accountant pays an employee, whose file our access rules keep from them: the account and the booking are asked
  of our app (contracts above; `RecordPaymentModalContent.tsx`, `Rules/RuleForm.tsx`, `usePaymentPrefill.ts`), and the list of unpaid
  invoices, which the server would refuse, no longer opens for such a party. Undoing a match says what it gives back: added
  `BankReconciliation/PaymentGivenBack.tsx`, shown in `BankTransactionUnreconcileModalBody.tsx` and `ActionLog/ActionLogDialogBody.tsx`,
  where the button is always there, with its word, and stays on the screen of a phone. `VoucherDifferenceModal.tsx`: a sum over a million
  no longer widens the window.
- `banking/src/lib/translate.ts` (`BANK_WORDS`): the words the bank says its own way are read under a context, whose French is at the end of
  `erpnext/locale/fr.po` and `main.pot`: « Transfer » (« Virement »), and « Bank Entry » (2026-12-27), the button that books a journal
  entry, « Écriture de journal », while the type of a Journal Entry stays « Écriture Bancaire ».
- `package.json`, `yarn.lock` and the build are upstream's: the screen is built on the instance with the rest of the app.

## « Ce plan d'amortissement a été créé… » (2026-12-25)

- `erpnext/locale/fr.po` — the msgstr of two notes of an Asset Depreciation Schedule (`This schedule was created when Asset
  {0} was {1} through Sales Invoice {2}.` and `… was restored due to Sales Invoice {1} cancellation.`) name the document as
  its own screen does, « plan d'amortissement », instead of « planification » and « planning », with a `# //// Neoffice`
  comment above each. In Neoffice « Planning » says who works, and when. Keep our msgstr at the next merge.
