//// Neoffice — added file (no upstream equivalent). The card that settles a payment gap can open the payment window on its
//// invoice ("See the detail", "Record another way"): the party and its account, then the invoice allocated and, when the gap is
//// settled, the rows the card was about to book as deductions, with the marks of their VAT.
import { useContext, useEffect, useState } from "react"
import { useAtom } from "jotai"
import { UseFormReturn } from "react-hook-form"
import { FrappeConfig, FrappeContext } from "frappe-react-sdk"
import { toast } from "sonner"
import { getCompanyCostCenter } from "@/lib/company"
import { today } from "@/lib/date"
import { neofficeApi } from "@/lib/neofficeApi"
import { flt } from "@/lib/numbers"
import _ from "@/lib/translate"
import { PaymentEntry } from "@/types/Accounts/PaymentEntry"
import { PaymentEntryDeduction } from "@/types/Accounts/PaymentEntryDeduction"
import { PaymentEntryReference } from "@/types/Accounts/PaymentEntryReference"
import { bankRecRecordPaymentPrefillAtom } from "./bankRecAtoms"

interface OutstandingInvoice {
	voucher_type: string
	voucher_no: string
	due_date: string
	invoice_amount: number
	outstanding_amount: number
	bill_no?: string
	payment_term?: string
	payment_term_outstanding?: string
	account?: string
	allocated_amount?: number
}

/** The party (and the invoice) a card asked the window to open on. Read once: it is forgotten when the window goes, so that the
 * next opening starts from the bank line alone. */
export const usePrefill = () => {
	const [asked, setAsked] = useAtom(bankRecRecordPaymentPrefillAtom)
	const [prefill] = useState(asked)
	useEffect(() => () => setAsked(null), [setAsked])
	return prefill
}

export const usePaymentPrefill = (form: UseFormReturn<PaymentEntry>, prefill: ReturnType<typeof usePrefill>, isWithdrawal: boolean) => {

	const { call } = useContext(FrappeContext) as FrappeConfig

	useEffect(() => {
		if (!prefill) return

		const company = form.getValues("company")

		const fill = async () => {
			const { message: party } = await call.get(neofficeApi("bank_reconciliation.get_party_details"), {
				company,
				party_type: prefill.party_type,
				party: prefill.party,
				date: today(),
			})
			form.setValue("party_name", party.party_name)
			form.setValue(isWithdrawal ? "paid_to" : "paid_from", party.party_account)

			if (!prefill.invoice) return

			const { message: open } = await call.get("erpnext.accounts.doctype.payment_entry.payment_entry.get_outstanding_reference_documents", {
				args: {
					company,
					posting_date: form.getValues("posting_date"),
					party_type: prefill.party_type,
					party: prefill.party,
					party_account: party.party_account,
					get_outstanding_invoices: true,
					allocate_payment_amount: 1,
				},
			})
			const invoice = (open as OutstandingInvoice[] | undefined)?.find((row) => row.voucher_no === prefill.invoice?.name)
			if (!invoice) {
				toast.warning(_("The invoice {0} is no longer open: choose the invoices in the form.", [prefill.invoice.name]))
				return
			}

			const deductions = (prefill.deductions ?? []).map((row) => ({
				...row,
				cost_center: row.cost_center || getCompanyCostCenter(company),
			})) as PaymentEntryDeduction[]

			// what the invoice receives: the payment and, when the gap is settled, the rows that make up the rest. A gap that is not
			// settled leaves the invoice due for what remains. Put here so that the window opens balanced (difference 0). Payment
			// Entry signs a shortfall the other way round for a payment made: positive when receiving, negative when paying.
			const paid = flt(form.getValues(isWithdrawal ? "paid_amount" : "received_amount"))
			const booked = deductions.reduce((sum, row) => sum + flt(row.amount), 0)
			const settled = flt(isWithdrawal ? paid - booked : paid + booked, 2)
			const allocated = Math.min(invoice.outstanding_amount, settled)
			const rest = flt(settled - allocated, 2)

			form.setValue("references", [{
				reference_doctype: invoice.voucher_type,
				reference_name: invoice.voucher_no,
				due_date: invoice.due_date,
				total_amount: invoice.invoice_amount,
				outstanding_amount: invoice.outstanding_amount,
				bill_no: invoice.bill_no,
				payment_term: invoice.payment_term,
				payment_term_outstanding: invoice.payment_term_outstanding,
				allocated_amount: allocated,
				account: invoice.account,
				exchange_rate: 1,
			} as unknown as PaymentEntryReference])
			form.setValue("deductions", deductions)
			form.setValue("total_allocated_amount", allocated)
			form.setValue("base_total_allocated_amount", allocated)
			form.setValue("unallocated_amount", rest)
			form.setValue("difference_amount", 0)
		}

		fill().catch((error) => console.error("The invoice of the card could not be put in the form", error))
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [])
}
