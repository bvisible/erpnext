import json
from datetime import date, datetime

import frappe
from frappe import _
from frappe.utils import escape_html, get_link_to_form, today


@frappe.whitelist(methods=["POST"])
def transaction_processing(data, from_doctype, to_doctype, args=None):
	frappe.has_permission(from_doctype, "read", throw=True)
	frappe.has_permission(to_doctype, "create", throw=True)

	if isinstance(data, str):
		deserialized_data = json.loads(data)
	else:
		deserialized_data = data

	if isinstance(args, str):
		args = frappe._dict(json.loads(args))

	# The checks above are doctype level, so on their own they let a caller convert documents they
	# cannot read. Each source document is checked before anything is enqueued.
	for row in deserialized_data:
		source_name = row.get("name")
		if not source_name or not isinstance(source_name, str):
			frappe.throw(_("Invalid name"), frappe.PermissionError)

		frappe.has_permission(from_doctype, "read", source_name, throw=True)

	statuses = get_statuses(from_doctype, deserialized_data)
	skipped_records = [d for d in deserialized_data if statuses.get(d.get("name")) in ("On Hold", "Closed")]

	deserialized_data = [d for d in deserialized_data if d not in skipped_records]

	length_of_data = len(deserialized_data)

	skipped_msg = ""

	if skipped_records:
		skipped_msg = _("{0} creation for the following records will be skipped.").format(to_doctype)

		skipped_msg += (
			"<br><br><ul>"
			+ "".join(_("<li>{}</li>").format(frappe.bold(row.get("name"))) for row in skipped_records)
			+ "</ul>"
		)

	if not length_of_data:
		frappe.msgprint(skipped_msg)
		return

	frappe.msgprint(
		_("Started a background job to create {1} {0}. {2}").format(to_doctype, length_of_data, skipped_msg)
	)
	frappe.enqueue(
		job,
		deserialized_data=deserialized_data,
		from_doctype=from_doctype,
		to_doctype=to_doctype,
		args=args,
	)


def get_statuses(doctype: str, rows: list) -> dict:
	if not frappe.get_meta(doctype).has_field("status"):
		return {}

	names = [row.get("name") for row in rows if isinstance(row.get("name"), str)]
	return dict(
		frappe.get_all(doctype, filters={"name": ["in", names]}, fields=["name", "status"], as_list=True)
	)


@frappe.whitelist(methods=["POST"])
def retry(date: str | None = None):
	frappe.only_for("System Manager")
	if not date:
		date = today()

	if date:
		failed_docs = frappe.db.get_all(
			"Bulk Transaction Log Detail",
			filters={"date": date, "transaction_status": "Failed", "retried": 0},
			fields=["name", "transaction_name", "from_doctype", "to_doctype", "creation"],
		)
		if not failed_docs:
			frappe.msgprint(_("There are no Failed transactions"))
		else:
			job = frappe.enqueue(
				retry_failed_transactions,
				failed_docs=failed_docs,
			)
			frappe.msgprint(
				_("Job: {0} has been triggered for processing failed transactions").format(
					get_link_to_form("RQ Job", job.id)
				)
			)


def retry_failed_transactions(failed_docs: list | None):
	if failed_docs:
		for log in failed_docs:
			if succeeded_since(log):
				update_log(log.name, "Failed", 1)
				continue

			try:
				frappe.db.savepoint("before_creation_state")
				task(log.transaction_name, log.from_doctype, log.to_doctype)
			except Exception:
				frappe.db.rollback(save_point="before_creation_state")
				update_log(log.name, "Failed", 1, str(frappe.get_traceback(with_context=True)))
			else:
				update_log(log.name, "Success", 1)


def succeeded_since(log: dict) -> bool:
	"""Whether a later run already created the target for this failed log's source document."""
	return bool(
		frappe.db.exists(
			"Bulk Transaction Log Detail",
			{
				"transaction_name": log.transaction_name,
				"from_doctype": log.from_doctype,
				"to_doctype": log.to_doctype,
				"transaction_status": "Success",
				"modified": [">", log.creation],
			},
		)
	)


def update_log(log_name, status, retried, err=None):
	frappe.db.set_value("Bulk Transaction Log Detail", log_name, "transaction_status", status)
	frappe.db.set_value("Bulk Transaction Log Detail", log_name, "retried", retried)
	if err:
		frappe.db.set_value("Bulk Transaction Log Detail", log_name, "error_description", err)


def job(deserialized_data, from_doctype, to_doctype, args):
	failed = []

	if args:
		# currently: flag-based transport to `task`
		frappe.flags.args = args

	for d in deserialized_data:
		try:
			doc_name = d.get("name")
			frappe.db.savepoint("before_creation_state")
			# //// Neoffice — the yes of the person, row by row: the desk marks each ticked quotation it told the person
			# //// had expired (« Convert anyway », neoffice-theme.js). A row without the mark is refused as before.
			task(doc_name, from_doctype, to_doctype, frappe.utils.cint(d.get("accept_expired_quotation")))
		except Exception:
			frappe.db.rollback(save_point="before_creation_state")
			failed.append(doc_name)
			create_log(
				doc_name,
				str(frappe.get_traceback(with_context=True)),
				from_doctype,
				to_doctype,
				status="Failed",
				log_date=str(date.today()),
			)
		else:
			create_log(doc_name, None, from_doctype, to_doctype, status="Success", log_date=str(date.today()))

	show_job_status(failed, len(deserialized_data), to_doctype)


def task(doc_name, from_doctype, to_doctype, accept_expired_quotation=0):
	# //// Neoffice — `accept_expired_quotation`: the person was told this quotation had expired and went on (see `job`).
	# //// It reaches quotation.validate_quotation_expiry in the args of the call, as the desk's own gesture sends it.
	# //// A retry (`retry_failed_transactions`) never carries it: a quotation that failed for its date stays refused.
	from erpnext.accounts.doctype.payment_entry import payment_entry
	from erpnext.accounts.doctype.purchase_invoice import purchase_invoice
	from erpnext.accounts.doctype.sales_invoice import sales_invoice
	from erpnext.buying.doctype.purchase_order import purchase_order
	from erpnext.buying.doctype.supplier_quotation import supplier_quotation
	from erpnext.selling.doctype.quotation import quotation
	from erpnext.selling.doctype.sales_order import sales_order
	from erpnext.stock.doctype.delivery_note import delivery_note
	from erpnext.stock.doctype.purchase_receipt import purchase_receipt

	mapper = {
		"Sales Order": {
			"Sales Invoice": sales_order.make_sales_invoice,
			"Delivery Note": sales_order.make_delivery_note,
			"Payment Entry": payment_entry.get_payment_entry,
		},
		"Sales Invoice": {
			"Delivery Note": sales_invoice.make_delivery_note,
			"Payment Entry": payment_entry.get_payment_entry,
		},
		"Delivery Note": {
			"Sales Invoice": delivery_note.make_sales_invoice,
			"Packing Slip": delivery_note.make_packing_slip,
		},
		"Quotation": {
			"Sales Order": quotation.make_sales_order,
			"Sales Invoice": quotation.make_sales_invoice,
		},
		"Supplier Quotation": {
			"Purchase Order": supplier_quotation.make_purchase_order,
		},
		"Purchase Order": {
			"Purchase Invoice": purchase_order.make_purchase_invoice,
			"Purchase Receipt": purchase_order.make_purchase_receipt,
			"Payment Entry": payment_entry.get_payment_entry,
		},
		"Purchase Invoice": {
			"Purchase Receipt": purchase_invoice.make_purchase_receipt,
			"Payment Entry": payment_entry.get_payment_entry,
		},
		"Purchase Receipt": {"Purchase Invoice": purchase_receipt.make_purchase_invoice},
	}

	hooks = frappe.get_hooks("bulk_transaction_task_mapper")
	for hook in hooks:
		mapper.update(frappe.get_attr(hook)())

	frappe.flags.bulk_transaction = True
	if to_doctype in ["Payment Entry"]:
		obj = mapper[from_doctype][to_doctype](from_doctype, doc_name)
	# //// Neoffice — the quotation mappers (the theme's bulk ones too) take the yes as `args`, like the desk's
	# //// open_mapped_doc: only a row the person said yes to reaches this branch (the job reads the mark of its row).
	elif from_doctype == "Quotation" and accept_expired_quotation:
		obj = mapper[from_doctype][to_doctype](doc_name, args={"accept_expired_quotation": 1})
	else:
		obj = mapper[from_doctype][to_doctype](doc_name)

	if obj:
		obj.flags.ignore_validate = True
		obj.set_title_field()
		obj.insert(ignore_mandatory=True)

	del obj
	del frappe.flags.bulk_transaction


def create_log(doc_name, e, from_doctype, to_doctype, status, log_date=None, restarted=0):
	transaction_log = frappe.new_doc("Bulk Transaction Log Detail")
	transaction_log.transaction_name = doc_name
	transaction_log.date = today()
	now = datetime.now()
	transaction_log.time = now.strftime("%H:%M:%S")
	transaction_log.transaction_status = status
	transaction_log.error_description = str(e)
	transaction_log.from_doctype = from_doctype
	transaction_log.to_doctype = to_doctype
	transaction_log.retried = restarted
	transaction_log.save(ignore_permissions=True)


def show_job_status(failed: list[str], deserialized_data_count: int, to_doctype: str) -> None:
	# //// Neoffice — upstream passed the three dialog titles as plain English literals and injected the
	# //// Neoffice — raw English document type name into the bodies. Worse, the three bodies carried
	# //// Neoffice — their <b><a> markup INSIDE the _() message: frappe._() strips HTML tags before the
	# //// Neoffice — catalogue lookup, so no French entry could ever match and they always showed in
	# //// Neoffice — English. We keep the markup outside _() (it is injected into a plain template),
	# //// Neoffice — translate the titles and the displayed document type, and keep the untranslated
	# //// Neoffice — document type for the link target (it builds a URL).
	# //// Frappe 16: upstream passes the failed names now and lists them under the message (get_failed_list).
	if not failed:
		frappe.msgprint(
			# //// Neoffice — see the block marker above: the markup stays outside _(), the document type is translated
			_("Creation of {0} successful").format(
				"<b><a href='/app/{}'>{}(s)</a></b>".format(
					to_doctype.lower().replace(" ", "-"), _(to_doctype)
				)
			),
			# //// Neoffice — see the block marker above: the dialog title is translated (ff9a2f9dda "fix(i18n): translate the bulk transaction dialog titles, doctype names and alert")
			title=_("Successful"),
			indicator="green",
			realtime=True,
		)
	elif len(failed) < deserialized_data_count:
		frappe.msgprint(
			# //// Neoffice — see the block marker above: the markup stays outside _(), the document type and the dialog title are translated (02ac651dfe "fix(i18n): keep the markup of the bulk transaction result messages outside _()"; ff9a2f9dda "fix(i18n): translate the bulk transaction dialog titles, doctype names and alert")
			_("Creation of {0} partially successful. Check {1}").format(
				_(to_doctype),
				'<b><a href="/app/bulk-transaction-log">{}</a></b>'.format(_("Bulk Transaction Log")),
			)
			+ get_failed_list(failed),
			title=_("Partially successful"),  # //// Neoffice — translated, see above
			indicator="orange",
			realtime=True,
		)
	else:
		frappe.msgprint(
			# //// Neoffice — see the block marker above: the markup stays outside _(), the document type and the dialog title are translated (02ac651dfe "fix(i18n): keep the markup of the bulk transaction result messages outside _()"; ff9a2f9dda "fix(i18n): translate the bulk transaction dialog titles, doctype names and alert")
			_("Creation of {0} failed. Check {1}").format(
				_(to_doctype),
				'<b><a href="/app/bulk-transaction-log">{}</a></b>'.format(_("Bulk Transaction Log")),
			)
			+ get_failed_list(failed),
			title=_("Failed"),  # //// Neoffice — translated, see above
			indicator="red",
			realtime=True,
		)


def get_failed_list(failed: list[str]) -> str:
	items = "".join(f"<li>{frappe.bold(escape_html(name))}</li>" for name in failed)
	return "<br><br>" + _("Could not be created from:") + f"<ul>{items}</ul>"
