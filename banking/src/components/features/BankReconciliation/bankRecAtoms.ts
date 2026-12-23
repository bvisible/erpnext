import { BankAccount } from "@/types/Accounts/BankAccount";
import { getDatesForTimePeriod } from "@/lib/date";
import { atom } from "jotai";
import { atomWithStorage, createJSONStorage } from "jotai/utils";
import { atomFamily } from 'jotai-family'
import { UnreconciledTransaction } from "./utils";
import { BankTransaction } from "@/types/Accounts/BankTransaction";
import { PaymentEntry } from "@/types/Accounts/PaymentEntry";
import { JournalEntry } from "@/types/Accounts/JournalEntry";

export interface SelectedBank extends Pick<BankAccount, 'name' | 'bank' | 'is_credit_card' | 'company' | 'account_name' | 'bank_account_no' | 'account' | 'account_type' | 'integration_id' | 'is_default' | 'last_integration_date'> {
    logo?: string,
    logoDark?: string,
    darkModeInvert?: boolean,
    logoClassName?: string,
    //// Neoffice — added: the symbol of a bank that has no full logo (BCGE), and the BIC and the IBAN's IID that name a Swiss bank
    logo_mark?: string,
    bic?: string | null,
    bank_iid?: string | null,
    account_currency?: string
}
export const selectedBankAccountAtom = atomWithStorage<SelectedBank | null>('bank-rec-selected-bank', null, undefined, {
    getOnInit: true
})

export const bankRecDateAtom = atomWithStorage<{ fromDate: string, toDate: string }>("bank-rec-date", {
    fromDate: getDatesForTimePeriod('This Month').fromDate,
    toDate: getDatesForTimePeriod('This Month').toDate
})

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export const bankRecClosingBalanceAtom = atomFamily((_id: string) => {
    return atom<{ value: number, stringValue: string | number | undefined }>({
        value: 0,
        stringValue: '0.00'
    })
})

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export const bankRecSelectedTransactionAtom = atomFamily((_id: string) => {
    return atom<UnreconciledTransaction[]>([])
})

//// Neoffice — added: the tab of the page that is shown. An atom, not the state of the page, so that a card of the bank files
//// (« Process the lines that wait ») can take the person to the reconciliation tab.
export const bankRecTabAtom = atom<string>("Match and Reconcile")
//// Neoffice — added: the lines of ONE bank file that still wait, when the person comes from « Process the N that wait » of the bank
//// files tab. The list of unreconciled lines then shows those lines only, under a chip that names the file; the chip's cross (or
//// « Clear filters ») brings the whole list back. `label` is the file's date as the person reads it, `lines` the bank transactions.
export const bankRecImportFilterAtom = atom<{ label: string, lines: string[] } | null>(null)
//// Neoffice — added: what the payment form opens on when a card that knows it asks for the form (« See the detail » of the gap card):
//// the customer or supplier of the invoice, the invoice allocated, and the rows the card was about to book, to be changed before one
//// validation. The form reads it once, when it opens, and clears it when it closes.
export interface RecordPaymentPrefill {
    party_type: string
    party: string
    invoice?: { doctype: string, name: string }
    deductions?: { account: string, amount: number, description?: string | null, cost_center?: string | null, _is_vat_line?: boolean, _is_base_for_vat?: boolean, _source_account?: string | null }[]
}
export const bankRecRecordPaymentPrefillAtom = atom<RecordPaymentPrefill | null>(null)

/** Action Modals */
export const bankRecTransferModalAtom = atom(false)
export const bankRecRecordPaymentModalAtom = atom(false)
export const bankRecRecordJournalEntryModalAtom = atom(false)

export const bankRecUnreconcileModalAtom = atom<string>('')

export const bankRecMatchFilters = atomWithStorage<string[]>('bank-rec-match-filters', ['payment_entry', 'journal_entry'])

//// Neoffice — added: draft Journal Entries (the entry made from a scanned ticket) are proposed too. ERPNext matches submitted vouchers only.
/** Include draft Journal Entries in matching - default true */
export const bankRecIncludeDraftJE = atomWithStorage<boolean>('bank-rec-include-draft-je', true)
//// Neoffice — added: the draft Journal Entry (name) the bank entry window reconciles, with or without a difference to the bank line.
//// null: a plain new bank entry.
export const bankRecDraftCompletionAtom = atom<string | null>(null)

export const bankRecSearchText = atom<string>('')
export const bankRecAmountFilter = atom<{ value: number, stringValue?: string | number }>({
    value: 0,
    stringValue: '' //// Neoffice — empty (upstream: '0.00'): with 0.00 written in it, the first figure typed was lost
})
export const bankRecTransactionTypeFilter = atom<string>('All')

export interface ActionLog {
    type: 'match' | 'payment' | 'transfer' | 'bank_entry'
    isBulk: boolean
    timestamp: number,
    items: ActionLogItem[],
    bulkCommonData?: {
        party_type?: string,
        party?: string,
        account?: string,
        bank_account?: string,
    }
}

export interface ActionLogItem {
    bankTransaction: BankTransaction,
    voucher: {
        reference_doctype: string,
        reference_name: string,
        reference_no?: string,
        reference_date?: string,
        posting_date: string,
        doc?: PaymentEntry | JournalEntry
    },
}

const actionLogStorage = createJSONStorage<ActionLog[]>(() => sessionStorage)

export const bankRecActionLog = atomWithStorage<ActionLog[]>('bank-rec-action-log', [], actionLogStorage, {
    getOnInit: true,
})