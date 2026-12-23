import { useAtomValue, useSetAtom } from "jotai"
import { bankRecDraftCompletionAtom, bankRecRecordJournalEntryModalAtom, bankRecSelectedTransactionAtom, bankRecUnreconcileModalAtom, selectedBankAccountAtom } from "./bankRecAtoms" //// Neoffice — bankRecDraftCompletionAtom: a draft entry to complete
import { DialogFooter, DialogClose } from "@/components/ui/dialog"
import _ from "@/lib/translate"
import { UnreconciledTransaction, useGetRuleForTransaction, useRefreshUnreconciledTransactions, useUpdateActionLog } from "./utils"
import { useFieldArray, useForm, useFormContext, useWatch } from "react-hook-form"
import { JournalEntry } from "@/types/Accounts/JournalEntry"
import { getCompanyCostCenter, getCompanyCurrency } from "@/lib/company"
import { FrappeConfig, FrappeContext, useFrappeGetCall, useFrappePostCall } from "frappe-react-sdk" //// Neoffice — useFrappeGetCall: the draft entry is read
import { toast } from "sonner"
import ErrorBanner from "@/components/ui/error-banner"
import { Button } from "@/components/ui/button"
import SelectedTransactionDetails from "./SelectedTransactionDetails"
import { AccountFormField, CurrencyFormField, DataField, DateField, LinkFormField, PartyTypeFormField, SmallTextField } from "@/components/ui/form-elements"
import { Form } from "@/components/ui/form"
import { useCallback, useContext, useMemo, useRef, useState } from "react"
import { useMultiFileUploadProgress } from "@/hooks/useMultiFileUploadProgress"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Checkbox } from "@/components/ui/checkbox"
import { ArrowDownRight, ArrowUpRight, Plus, Trash2 } from "lucide-react"
import { evaluateAmountFormula } from "@/lib/amountFormula"
import { flt, formatCurrency } from "@/lib/numbers"
import { cn } from "@/lib/utils"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import SelectedTransactionsTable from "./SelectedTransactionsTable"
import { JournalEntryAccount } from "@/types/Accounts/JournalEntryAccount"
import { BankTransaction } from "@/types/Accounts/BankTransaction"
import FileUploadBanner from "@/components/common/FileUploadBanner"
import { Label } from "@/components/ui/label"
import { FileDropzone } from "@/components/ui/file-dropzone"
import { useGetAccounts } from "@/components/common/AccountsDropdown"
import { useHotkeys } from "react-hotkeys-hook"
//// Neoffice — the entry is shown before it is booked, with its VAT; the draft entry of a ticket is completed in this same table
import { neofficeApi } from "@/lib/neofficeApi"
import JournalEntryPreview, { JournalEntryPreviewData } from "./JournalEntryPreview"
import { DraftAttachments, DraftCompletion, DraftCompletionNotice } from "./DraftCompletion"

//// Neoffice — what our server answers: the name of the entry (what it always answered) and the entry itself, for the history
interface BookedEntry {
    transaction: BankTransaction
    journal_entry: string
    journal_entry_doc: JournalEntry
}

const RecordBankEntryModalContent = () => {

    const selectedBankAccount = useAtomValue(selectedBankAccountAtom)

    const selectedTransaction = useAtomValue(bankRecSelectedTransactionAtom(selectedBankAccount?.name ?? ''))

    //// Neoffice — the draft entry being completed: its rows and the difference with the bank line come from the server
    const completing = useAtomValue(bankRecDraftCompletionAtom)
    //// Neoffice — read again at every opening (never while the form is being filled): the ticket may have been corrected since
    const { data: draft, error: draftError, isValidating: readingDraft } = useFrappeGetCall<{ message: DraftCompletion }>(
        neofficeApi('bank_reconciliation.get_draft_je_difference'),
        { bank_transaction_name: selectedTransaction?.[0]?.name, journal_entry_name: completing },
        completing && selectedTransaction?.length === 1 ? undefined : null,
        { revalidateOnFocus: false, revalidateOnReconnect: false, dedupingInterval: 0 }
    )

    if (!selectedTransaction || !selectedBankAccount || selectedTransaction.length === 0) {
        return <div className='p-4'>
            <span className='text-center'>{_("No transaction selected")}</span>
        </div>
    }

    //// Neoffice — added: the form filled with the rows of the ticket
    if (completing && selectedTransaction.length === 1) {
        if (draftError) return <ErrorBanner error={draftError} />
        if (readingDraft || !draft?.message) return <div className='p-4 text-ink-gray-5'>{_("Loading...")}</div>
        return <BankEntryForm
            key={completing}
            selectedTransaction={selectedTransaction[0]}
            draft={{ ...draft.message, journal_entry: completing }} />
    }

    if (selectedTransaction.length === 1) {
        return <BankEntryForm
            selectedTransaction={selectedTransaction[0]} />
    }

    return <BulkBankEntryForm
        selectedTransactions={selectedTransaction}
    />

}

const BulkBankEntryForm = ({ selectedTransactions }: { selectedTransactions: UnreconciledTransaction[] }) => {

    const form = useForm<{
        account: string
    }>({
        defaultValues: {
            account: ''
        }
    })

    //// Neoffice — our method: the VAT of each line is taken out as the rule of the account says. ERPNext's books the whole amount.
    const { call, loading, error } = useFrappePostCall<{ message: BookedEntry[] }>(neofficeApi('bank_reconciliation.create_bulk_bank_entry_and_reconcile'))

    const onReconcile = useRefreshUnreconciledTransactions()
    const addToActionLog = useUpdateActionLog()

    const setIsOpen = useSetAtom(bankRecRecordJournalEntryModalAtom)

    const onSubmit = (data: { account: string }) => {

        call({
            bank_transactions: selectedTransactions.map(transaction => transaction.name),
            account: data.account
        }).then(({ message: booked }) => {
            //// Neoffice — our server answers the name of the entry and the entry apart
            const message = booked.map((item) => ({ transaction: item.transaction, journal_entry: item.journal_entry_doc }))

            addToActionLog({
                type: 'bank_entry',
                timestamp: (new Date()).getTime(),
                isBulk: true,
                items: message.map((item) => ({
                    bankTransaction: item.transaction,
                    voucher: {
                        reference_doctype: "Journal Entry",
                        reference_name: item.journal_entry.name,
                        doc: item.journal_entry,
                        posting_date: item.journal_entry.posting_date,
                    }
                })),
                bulkCommonData: {
                    account: data.account,
                }
            })

            toast.success(_("Bank Entries Created"), {
                duration: 4000,
            })

            // Set this to the last selected transaction
            onReconcile(selectedTransactions[selectedTransactions.length - 1])
            setIsOpen(false)
        })
    }

    return <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit)}>
            <div className="flex flex-col gap-4">
                {error && <ErrorBanner error={error} />}
                <SelectedTransactionsTable />

                <div className="grid grid-cols-3 gap-4">
                    <AccountFormField
                        name='account'
                        filterFunction={(acc) => {
                            // Do not allow payable and receivable accounts
                            return acc.account_type !== 'Payable' && acc.account_type !== 'Receivable'
                        }}
                        label={_('Account')}
                        isRequired
                    />
                </div>

                <DialogFooter>
                    <DialogClose asChild>
                        <Button size='md' variant={'outline'} disabled={loading}>{_("Cancel")}</Button>
                    </DialogClose>
                    <Button size='md' type='submit' disabled={loading}>{_("Submit")}</Button>
                </DialogFooter>
            </div>
        </form>
    </Form>
}


interface BankEntryFormData extends Pick<JournalEntry, 'voucher_type' | 'cheque_date' | 'posting_date' | 'cheque_no' | 'user_remark'> {
    entries: JournalEntry['accounts']
}


//// Neoffice — `draft`: the entry of a scanned ticket that this bank line pays
const BankEntryForm = ({ selectedTransaction, draft }: { selectedTransaction: UnreconciledTransaction, draft?: DraftCompletion }) => {

    const selectedBankAccount = useAtomValue(selectedBankAccountAtom)

    const { data: rule } = useGetRuleForTransaction(selectedTransaction)

    const setIsOpen = useSetAtom(bankRecRecordJournalEntryModalAtom)
    //// Neoffice — added: the window closed from here forgets the draft entry too
    const setCompleting = useSetAtom(bankRecDraftCompletionAtom)

    const onClose = () => {
        setIsOpen(false)
        setCompleting(null) //// Neoffice — see above
    }

    const isWithdrawal = (selectedTransaction.withdrawal && selectedTransaction.withdrawal > 0) ? true : false

    const defaultAccounts = useMemo(() => {

        const isWithdrawal = (selectedTransaction.withdrawal && selectedTransaction.withdrawal > 0) ? true : false

        const accounts: Partial<JournalEntryAccount>[] = [
            {
                account: selectedBankAccount?.account ?? '',
                bank_account: selectedTransaction.bank_account,
                // Bank is debited if it's a deposit
                debit: isWithdrawal ? 0 : selectedTransaction.unallocated_amount,
                credit: isWithdrawal ? selectedTransaction.unallocated_amount : 0,
                party_type: '',
                party: '',
                cost_center: ''
            }]

        // If there is no rule, we can just add the entries for the bank account transaction and the other side will be the reverse
        if (!rule) {
            accounts.push(
                {
                    account: '',
                    // Amounts will be the reverse of the bank account transaction
                    debit: isWithdrawal ? selectedTransaction.unallocated_amount : 0,
                    credit: isWithdrawal ? 0 : selectedTransaction.unallocated_amount,
                    cost_center: getCompanyCostCenter(selectedTransaction.company ?? '') ?? '',
                }
            )
        } else {
            // Rule exists, so we need to check the type of rule
            if (!rule.bank_entry_type || rule.bank_entry_type === "Single Account") {
                // Only a single account needs to be added
                accounts.push({
                    account: rule.account ?? '',
                    // Amounts will be the reverse of the bank account transaction
                    debit: isWithdrawal ? selectedTransaction.unallocated_amount : 0,
                    credit: isWithdrawal ? 0 : selectedTransaction.unallocated_amount,
                    cost_center: getCompanyCostCenter(selectedTransaction.company ?? '') ?? '',
                })
            } else {
                // For multiple accounts, we need to loop over and add entries for each
                // The last row will just be the remaining amount
                let hasTotallyEmptyRowEarlier = false;

                let totalDebits = isWithdrawal ? 0 : selectedTransaction.unallocated_amount ?? 0
                let totalCredits = isWithdrawal ? selectedTransaction.unallocated_amount ?? 0 : 0

                for (let i = 0; i < (rule.accounts?.length ?? 0); i++) {

                    const acc = rule.accounts?.[i]
                    // If it's the last row, add the difference amount
                    if (i === (rule.accounts?.length ?? 0) - 1 && !hasTotallyEmptyRowEarlier) {

                        const differenceAmount = flt(totalDebits - totalCredits, 2)
                        accounts.push({
                            account: acc?.account ?? '',
                            debit: differenceAmount > 0 ? 0 : Math.abs(differenceAmount),
                            credit: differenceAmount > 0 ? Math.abs(differenceAmount) : 0,
                            cost_center: getCompanyCostCenter(selectedTransaction.company ?? '') ?? '',
                            user_remark: acc?.user_remark ?? '',
                        })
                    } else {

                        const transactionAmount = selectedTransaction.unallocated_amount ?? 0
                        if (!acc?.debit && !acc?.credit) {
                            hasTotallyEmptyRowEarlier = true;
                        }

                        const computedDebit = acc?.debit ? flt(evaluateAmountFormula(acc.debit, transactionAmount), 2) : 0
                        const computedCredit = acc?.credit ? flt(evaluateAmountFormula(acc.credit, transactionAmount), 2) : 0

                        totalDebits = flt(totalDebits + computedDebit, 2)
                        totalCredits = flt(totalCredits + computedCredit, 2)
                        accounts.push({
                            account: acc?.account ?? '',
                            debit: computedDebit,
                            credit: computedCredit,
                            cost_center: getCompanyCostCenter(selectedTransaction.company ?? '') ?? '',
                            user_remark: acc?.user_remark ?? '',
                        })
                    }
                }
            }
        }

        return accounts

    }, [rule, selectedTransaction, selectedBankAccount])

    //// Neoffice — added: for a ticket, the bank row, the rows of its entry and the row of the difference
    const draftAccounts = useMemo(() => draft
        // a row without a party comes with null, which would leave the list of party types without its placeholder
        ? [defaultAccounts[0], ...draft.entries, ...(draft.difference_entry ? [draft.difference_entry] : [])].map(row => ({ ...row, party_type: row.party_type ?? '' }))
        : null, [draft, defaultAccounts])

    const form = useForm<BankEntryFormData>({
        defaultValues: {
            //// Neoffice — a ticket keeps its own type, reference, remark and date (as the reference date); the entry takes the date
            //// of the bank line, the value date: a card is debited one or two days after the ticket.
            voucher_type: (draft?.voucher_type as JournalEntry['voucher_type'] | undefined) ?? (selectedBankAccount?.is_credit_card ? 'Credit Card Entry' : 'Bank Entry'),
            cheque_date: draft?.cheque_date || selectedTransaction.date,
            posting_date: selectedTransaction.date,
            cheque_no: (draft?.cheque_no || selectedTransaction.reference_number || selectedTransaction.description || '').slice(0, 140), //// Neoffice — idem
            user_remark: draft ? (draft.user_remark ?? '') : selectedTransaction.description, //// Neoffice — idem
            entries: (draftAccounts ?? defaultAccounts) as JournalEntry['accounts'], //// Neoffice — idem
        }
    })

    const onReconcile = useRefreshUnreconciledTransactions()

    //// Neoffice — our methods: the entry is shown first (nothing saved) with the VAT taken out of each amount, then booked. The
    //// entry of a ticket is not made anew: the SAME one is rewritten and submitted, so it stays linked to its scan.
    const [preview, setPreview] = useState<JournalEntryPreviewData | null>(null)
    const [vatDisabled, setVatDisabled] = useState(false)
    const [keepOpen, setKeepOpen] = useState(false)
    const { call: previewBankEntry, loading: previewLoading, error: previewError } = useFrappePostCall<{ message: JournalEntryPreviewData }>(neofficeApi('bank_reconciliation.preview_bank_entry_with_vat'))
    const { call: createBankEntry, loading: submitLoading, error: submitError, isCompleted, reset: resetSubmit } = useFrappePostCall<{ message: BookedEntry }>(
        neofficeApi(draft ? 'bank_reconciliation.complete_draft_je_and_reconcile' : 'bank_reconciliation.create_bank_entry_and_reconcile'))
    const loading = previewLoading || submitLoading

    const setBankRecUnreconcileModalAtom = useSetAtom(bankRecUnreconcileModalAtom)
    const addToActionLog = useUpdateActionLog()

    const { file: frappeFile } = useContext(FrappeContext) as FrappeConfig

    const [isUploading, setIsUploading] = useState(false)
    const { uploadProgress, startTracking, updateFileProgress, resetProgress } = useMultiFileUploadProgress()

    const [files, setFiles] = useState<File[]>([])

    //// Neoffice — added: the form asks what will be booked; the switch of the VAT asks again at once, a stale answer would be
    //// worse than none. The amounts are always read as gross (VAT included).
    const onPreview = (data: BankEntryFormData, withoutVat = vatDisabled) => {
        if (loading) return
        previewBankEntry({
            bank_transaction_name: selectedTransaction.name,
            ...data,
            is_vat_excluded: false,
            disable_vat_calculation: withoutVat,
            ...(draft ? { keep_open: keepOpen } : {}),
        }).then(({ message }) => setPreview(message)).catch(console.error)
    }

    const onVatToggle = () => {
        setVatDisabled(!vatDisabled)
        onPreview(form.getValues(), !vatDisabled)
    }

    const onEdit = () => {
        setPreview(null)
        resetSubmit()
    }

    //// Neoffice — added: "leave the rest open" takes the row of the difference away (the bank row then follows the rest), and
    //// puts it back when it is unticked.
    const onKeepOpenChange = (keep: boolean) => {
        setKeepOpen(keep)
        if (!draft?.difference_entry) return
        const rows = form.getValues('entries')
        const last = draft.entries.length + 1
        if (keep && rows.length > last) {
            form.setValue('entries', rows.slice(0, last))
        } else if (!keep && rows.length <= last) {
            form.setValue('entries', [...rows, draft.difference_entry as JournalEntryAccount])
        }
    }

    const onSubmit = (data: BankEntryFormData) => {

        //// Neoffice — the key can be pressed twice: one entry for one confirmation
        if (loading) return

        createBankEntry({
            bank_transaction_name: selectedTransaction.name,
            ...data,
            //// Neoffice — what the preview was asked with; the draft entry to rewrite, when there is one
            is_vat_excluded: false,
            disable_vat_calculation: vatDisabled,
            ...(draft ? { journal_entry_name: draft.journal_entry, keep_open: keepOpen } : {}),
        }).then(async ({ message: booked }) => {
            //// Neoffice — our server answers the name of the entry and the entry apart
            const message = { transaction: booked.transaction, journal_entry: booked.journal_entry_doc }

            addToActionLog({
                type: 'bank_entry',
                isBulk: false,
                timestamp: (new Date()).getTime(),
                items: [
                    {
                        bankTransaction: message.transaction,
                        voucher: {
                            reference_doctype: "Journal Entry",
                            reference_name: message.journal_entry.name,
                            reference_no: message.journal_entry.cheque_no,
                            reference_date: message.journal_entry.cheque_date,
                            posting_date: message.journal_entry.posting_date,
                            doc: message.journal_entry,
                        }
                    }
                ]
            })
            toast.success(_("Bank Entry Created"), {
                duration: 4000,
                closeButton: true,
                action: {
                    label: _("Undo"),
                    onClick: () => setBankRecUnreconcileModalAtom(selectedTransaction.name)
                },
                actionButtonStyle: {
                    backgroundColor: "rgb(0, 138, 46)"
                }
            })

            if (files.length > 0) {
                setIsUploading(true)
                startTracking(files.length)

                const uploadPromises = files.map((f, fileIndex) => {
                    return frappeFile.uploadFile(f, {
                        isPrivate: true,
                        doctype: "Journal Entry",
                        docname: message.journal_entry.name,
                    }, (_bytesUploaded, _totalBytes, progress) => {
                        updateFileProgress(fileIndex, progress?.progress ?? 0)
                    })
                })

                return Promise.all(uploadPromises).then(() => {
                    resetProgress()
                    setIsUploading(false)
                }).catch((error) => {
                    console.error(error)
                    toast.error(_("Error uploading attachments"), {
                        duration: 4000,
                    })
                    resetProgress()
                    setIsUploading(false)
                })
            } else {
                return Promise.resolve()
            }

        }).then(() => {
            onReconcile(selectedTransaction)
            onClose()
        //// Neoffice — a refusal is shown in the preview by its banner; it was an unhandled rejection
        }).catch(console.error)
    }


    useHotkeys('meta+s', () => {
        //// Neoffice — the form asks for the preview, the preview books
        if (preview) {
            if (preview.is_balanced) onSubmit(form.getValues())
        } else if (!draft || draft.can_complete) {
            form.handleSubmit((data) => onPreview(data))()
        }
    }, {
        enabled: true,
        preventDefault: true,
        enableOnFormTags: true
    })

    if (isUploading && isCompleted) {
        return <FileUploadBanner uploadProgress={uploadProgress} />
    }

    //// Neoffice — added: what will be booked, before it is
    if (preview) {
        return <JournalEntryPreview
            preview={preview}
            files={files}
            vatDisabled={vatDisabled}
            loading={loading}
            error={submitError ?? previewError}
            onVatToggle={onVatToggle}
            onEdit={onEdit}
            onConfirm={() => onSubmit(form.getValues())} />
    }

    return <Form {...form}>
        {/* //// Neoffice — the form is sent to the preview, which books */}
        <form onSubmit={form.handleSubmit((data) => onPreview(data))}>
            <div className='flex flex-col gap-4'>
                {previewError && <ErrorBanner error={previewError} />}
                <div className='grid grid-cols-2 gap-4'>
                    <SelectedTransactionDetails transaction={selectedTransaction} />

                    <div className='flex flex-col gap-4'>
                        <div className='grid grid-cols-2 gap-4'>
                            <DateField
                                name='posting_date'
                                label={_("Posting Date")}
                                isRequired
                                inputProps={{ autoFocus: false }}
                            />
                            <DateField
                                name='cheque_date'
                                label={_("Reference Date")}
                                isRequired
                                inputProps={{ autoFocus: false }}
                                rules={{
                                    required: _("Reference Date is required"),
                                }}
                            />
                        </div>
                        <DataField name='cheque_no' label={_("Reference")} isRequired inputProps={{ autoFocus: false }}
                            rules={{
                                required: _("Reference is required"),
                            }} />
                    </div>
                </div>

                {/* //// Neoffice — added: the bank against the ticket, in one line */}
                {draft && <DraftCompletionNotice draft={draft} bankDate={selectedTransaction.date} keepOpen={keepOpen} onKeepOpenChange={onKeepOpenChange} />}

                <div>
                    <Entries company={selectedTransaction.company ?? ''} isWithdrawal={isWithdrawal} currency={selectedTransaction.currency ?? getCompanyCurrency(selectedTransaction.company ?? '')} />
                </div>
                <div className='flex flex-col gap-2'>
                    <div className='grid grid-cols-2 gap-4'>
                        <SmallTextField
                            name='user_remark'
                            label={_("Remarks")}
                        />
                        <div
                            data-slot="form-item"
                            className="flex flex-col gap-2"
                        >
                            <Label>{_("Attachments")}</Label>
                            {/* //// Neoffice — added: the documents the ticket already carries */}
                            {draft && <DraftAttachments draft={draft} />}
                            <FileDropzone large files={files} setFiles={setFiles} className="border-2 rounded-xl bg-transparent" />{/* //// Neoffice — large (file-dropzone.tsx) */}
                        </div>
                    </div>
                </div>

                <DialogFooter>
                    <DialogClose asChild>
                        <Button size='md' variant={'outline'} disabled={loading}>{_("Cancel")}</Button>
                    </DialogClose>
                    {/* //// Neoffice — "Preview", not "Submit": nothing is booked by this button */}
                    <Button size='md' type='submit' disabled={loading || (!!draft && !draft.can_complete)}>{loading ? _("Loading...") : _("Preview")}</Button>
                </DialogFooter>
            </div>
        </form>
    </Form>

}

const Entries = ({ company, isWithdrawal, currency }: { company: string, isWithdrawal: boolean, currency: string }) => {

    const { getValues, setValue, control } = useFormContext<BankEntryFormData>()

    const { call } = useContext(FrappeContext) as FrappeConfig

    const partyMapRef = useRef<Record<string, string>>({})

    const onPartyChange = (value: string, index: number) => {
        // Get the account for the party type
        if (value) {
            if (partyMapRef.current[value]) {
                setValue(`entries.${index}.account`, partyMapRef.current[value])
            } else {
                call.get('erpnext.accounts.party.get_party_account', {
                    party: value,
                    party_type: getValues(`entries.${index}.party_type`),
                    company: company
                }).then((result: { message: string }) => {
                    setValue(`entries.${index}.account`, result.message)
                    partyMapRef.current[value] = result.message
                })
            }
        } else {
            setValue(`entries.${index}.account`, '')
        }
    }

    const { data: accounts } = useGetAccounts()

    const onAccountChange = (value: string, index: number) => {
        // If it's an income or expense account, get the default cost center
        if (value) {
            const account = accounts?.find((acc) => acc.name === value)
            if (account && account.report_type === "Profit and Loss") {
                // Set the default company cost center
                setValue(`entries.${index}.cost_center`, getCompanyCostCenter(company) ?? '')
                return
            }
        }

        setValue(`entries.${index}.cost_center`, '')
    }

    const { fields, append, remove } = useFieldArray({
        control: control,
        name: 'entries'
    })

    const onAdd = useCallback(() => {
        const existingEntries = getValues('entries')
        const totalDebits = existingEntries.reduce((acc, curr) => flt(acc + (curr.debit ?? 0), 2), 0)
        const totalCredits = existingEntries.reduce((acc, curr) => flt(acc + (curr.credit ?? 0), 2), 0)

        const remainingAmount = flt(totalDebits - totalCredits, 2)

        // Remaining amount is credit if it's positive - since some debit is pending to be cleared.
        const debitAmount = remainingAmount > 0 ? 0 : Math.abs(remainingAmount)
        const creditAmount = remainingAmount > 0 ? Math.abs(remainingAmount) : 0

        append({
            party_type: '',
            party: '',
            account: '',
            debit: debitAmount,
            credit: creditAmount,
            cost_center: getCompanyCostCenter(company) ?? ''
        } as JournalEntryAccount, {
            focusName: `entries.${existingEntries.length}.account`
        })
    }, [company, append, getValues])

    const [selectedRows, setSelectedRows] = useState<number[]>([])

    const onSelectRow = useCallback((index: number) => {
        setSelectedRows(prev => {
            if (prev.includes(index)) {
                return prev.filter(i => i !== index)
            }
            return [...prev, index]
        })
    }, [])

    const onSelectAll = useCallback(() => {
        setSelectedRows(prev => {
            if (prev.length === fields.length) {
                return []
            }
            return [...fields.map((_, index) => index)]
        })
    }, [fields])

    const onRemove = useCallback(() => {
        // Do not remove the first row
        remove(selectedRows.filter(index => index !== 0))
        setSelectedRows([])
    }, [remove, selectedRows])

    /**
     * When add difference is clicked, check if the last row has nothing filled in.
     * If last row is empty (no debit or credit), then set that row's amount. Else, add a new row with the difference amount.
     */
    const onAddDifferenceClicked = () => {

        const existingEntries = getValues('entries')
        const totalDebits = existingEntries.reduce((acc, curr) => flt(acc + (curr.debit ?? 0), 2), 0)
        const totalCredits = existingEntries.reduce((acc, curr) => flt(acc + (curr.credit ?? 0), 2), 0)

        const lastIndex = existingEntries.length - 1

        const isLastRowEmpty = (existingEntries[lastIndex]?.debit === 0 || existingEntries[lastIndex]?.debit === undefined) && (existingEntries[lastIndex]?.credit === 0 || existingEntries[lastIndex]?.credit === undefined)

        const remainingAmount = flt(totalDebits - totalCredits, 2)

        // Remaining amount is credit if it's positive - since some debit is pending to be cleared.
        const debitAmount = remainingAmount > 0 ? 0 : Math.abs(remainingAmount)
        const creditAmount = remainingAmount > 0 ? Math.abs(remainingAmount) : 0

        if (isLastRowEmpty) {
            setValue(`entries.${lastIndex}.debit`, debitAmount)
            setValue(`entries.${lastIndex}.credit`, creditAmount)
        } else {
            append({
                party_type: '',
                party: '',
                account: '',
                debit: debitAmount,
                credit: creditAmount,
                cost_center: getCompanyCostCenter(company) ?? ''
            } as JournalEntryAccount, {
                focusName: `entries.${existingEntries.length}.account`
            })
        }
    }



    return <div className="flex flex-col gap-2">
        {/* //// Neoffice — fixed columns: with automatic ones a long account name pushed the debit and the credit out of the
            //// window. The widths below add up to the table, and each control fills its cell. */}
        <Table className="neoffice-rows table-fixed min-w-[900px]">
            <TableHeader>
                <TableRow>
                    {/* //// Neoffice — w-10: a width of ours */}
                    <TableHead className="w-10"><Checkbox
                        disabled={fields.length === 0}
                        // Make this accessible to screen readers
                        aria-label={_("Select all")}
                        checked={selectedRows.length > 0 && selectedRows.length === fields.length}
                        onCheckedChange={onSelectAll} /></TableHead>
                    <TableHead className="w-[24%]">{_("Party")}</TableHead>{/* //// Neoffice — widths of ours */}
                    <TableHead className="w-[20%]">{_("Account")}</TableHead>
                    <TableHead className="w-[14%]">{_("Cost Center")}</TableHead>
                    <TableHead className="w-[14%]">{_("Remarks")}</TableHead>
                    <TableHead className="w-[14%] text-end">{_("Debit")}</TableHead>
                    <TableHead className="w-[14%] text-end">{_("Credit")}</TableHead>
                </TableRow>
            </TableHeader>
            <TableBody>
                {fields.map((field, index) => (
                    <TableRow key={field.id} className={index === 0 ? 'bg-surface-gray-1 cursor-not-allowed' : ''} title={index === 0 ? _("This is the bank account entry. You cannot edit it.") : ''}>
                        <TableCell>
                            <Checkbox
                                checked={selectedRows.includes(index)}
                                onCheckedChange={() => onSelectRow(index)}
                                // Make this accessible to screen readers
                                aria-label={_("Select row {0}", [String(index + 1)])}
                                disabled={index === 0}
                            />
                        </TableCell>

                        <TableCell className="align-top">
                            {/* //// Neoffice — max-md: the type over the party on a phone */}
                            <div className="flex max-md:flex-col max-md:gap-2">
                                <PartyTypeFormField
                                    name={`entries.${index}.party_type`}
                                    label={_("Party Type")}
                                    isRequired
                                    readOnly={index === 0}
                                    hideLabel
                                    inputProps={{
                                        type: isWithdrawal ? 'Payable' : 'Receivable',
                                        triggerProps: {
                                            className: 'rounded-e-none',
                                            tabIndex: -1
                                        },
                                        readOnly: index === 0,
                                    }} />
                                <PartyField index={index} onChange={onPartyChange} readOnly={index === 0} />
                            </div>

                        </TableCell>
                        <TableCell className="align-top">
                            <AccountFormField
                                name={`entries.${index}.account`}
                                label={_("Account")}
                                rules={{
                                    required: _("Account is required"),
                                    onChange: (event) => {
                                        onAccountChange(event.target.value, index)
                                    }
                                }}
                                buttonClassName="w-full" //// Neoffice — the control fills its cell
                                readOnly={index === 0}
                                isRequired
                                hideLabel
                            />
                        </TableCell>
                        <TableCell className="align-top">
                            <LinkFormField
                                doctype="Cost Center"
                                name={`entries.${index}.cost_center`}
                                label={_("Cost Center")}
                                filters={[["company", "=", company], ["is_group", "=", 0], ["disabled", "=", 0]]}
                                buttonClassName="w-full" //// Neoffice — the control fills its cell
                                readOnly={index === 0}
                                hideLabel
                            />
                        </TableCell>
                        <TableCell className="align-top">
                            <DataField
                                name={`entries.${index}.user_remark`}
                                label={_("Remarks")}
                                readOnly={index === 0}
                                inputProps={{
                                    placeholder: _("e.g. Bank Charges"),
                                    className: 'w-full', //// Neoffice — the control fills its cell
                                    readOnly: index === 0
                                }}
                                hideLabel
                            />
                        </TableCell>
                        <TableCell className={cn("text-end align-top")}>
                            <CurrencyFormField
                                name={`entries.${index}.debit`}
                                label={_("Debit")}
                                isRequired
                                hideLabel
                                readOnly={index === 0}
                                style={index === 0 ? !isWithdrawal ? {
                                    color: "var(--color-ink-gray-8)",
                                } : {} : {}}
                                currency={currency}
                                leftSlot={index === 0 && !isWithdrawal ? <Tooltip>
                                    <TooltipTrigger asChild><ArrowDownRight className="text-ink-green-3" /></TooltipTrigger>
                                    <TooltipContent>{_("Bank account debit for deposit")}</TooltipContent>
                                </Tooltip> : undefined}
                            />
                        </TableCell>
                        <TableCell className={cn("text-end align-top")}>
                            <CurrencyFormField
                                name={`entries.${index}.credit`}
                                style={index === 0 && isWithdrawal ? {
                                    color: "var(--color-ink-gray-8)",
                                } : {}}
                                label={_("Credit")}
                                isRequired
                                hideLabel
                                readOnly={index === 0}
                                currency={currency}
                                leftSlot={index === 0 && isWithdrawal ? <Tooltip>
                                    <TooltipTrigger asChild><ArrowUpRight className="text-ink-red-3" /></TooltipTrigger>
                                    <TooltipContent>{_("Bank account credit for withdrawal")}</TooltipContent>
                                </Tooltip> : undefined}
                            />
                        </TableCell>
                    </TableRow>
                ))}
            </TableBody>
        </Table>
        {/* //// Neoffice — flex-wrap: the totals left the screen of a phone */}
        <div className="flex justify-between gap-2 max-md:flex-wrap">
            <div className="flex gap-2 justify-end">
                <div>
                    <Button size='sm' type='button' variant={'outline'} onClick={onAdd}><Plus /> {_("Add Row")}</Button>
                </div>
                {selectedRows.length > 0 && <div>
                    <Button size='sm' type='button' theme="red" onClick={onRemove}><Trash2 /> {_("Remove")}</Button>
                </div>}
            </div>
            <Summary currency={currency} addRow={onAddDifferenceClicked} />
        </div>
    </div>

}

const PartyField = ({ index, onChange, readOnly }: { index: number, onChange: (value: string, index: number) => void, readOnly: boolean }) => {

    const { control } = useFormContext<BankEntryFormData>()

    const party_type = useWatch({
        control,
        name: `entries.${index}.party_type`
    })

    if (!party_type) {
        // //// Neoffice — contents, max-md:hidden: on a phone the party is under its type, and waits for it out of sight
        return <div className="contents max-md:hidden"><DataField
            name={`entries.${index}.party`}
            label={_("Party")}
            isRequired
            inputProps={{
                disabled: true,
                className: 'rounded-s-none border-s-0 w-full' //// Neoffice — w-full: the control fills its cell
            }}
            hideLabel
        /></div>
    }

    return <LinkFormField
        name={`entries.${index}.party`}
        label={_("Party")}
        rules={{
            onChange: (event) => {
                onChange(event.target.value, index)
            },
        }}
        hideLabel
        readOnly={readOnly}
        buttonClassName="rounded-s-none border-s-0 w-full" //// Neoffice — w-full: the control fills its cell
        doctype={party_type}

    />
}

const Summary = ({ currency, addRow }: { currency: string, addRow: () => void }) => {

    const { control } = useFormContext<BankEntryFormData>()

    const entries = useWatch({ control, name: 'entries' })

    const { total, totalCredits, totalDebits } = useMemo(() => {
        // Do a total debits - total credits
        const totalDebits = entries.reduce((acc, curr) => flt(acc + (curr.debit ?? 0), 2), 0)
        const totalCredits = entries.reduce((acc, curr) => flt(acc + (curr.credit ?? 0), 2), 0)
        return { total: flt(totalDebits - totalCredits, 2), totalDebits, totalCredits }
    }, [entries])

    const onAddRow = useCallback(() => {
        addRow()
    }, [addRow])

    const TextComponent = ({ className, children }: { className?: string, children: React.ReactNode }) => {
        return <span className={cn("w-32 text-end font-medium text-sm font-numeric", className)}>{children}</span>
    }

    return <div className="flex flex-col gap-2 items-end max-md:ms-auto">{/* //// Neoffice — max-md: a phone */}
        <div className="flex gap-2 justify-between">
            <TextComponent>{_("Total Debit")}</TextComponent>
            <TextComponent>{formatCurrency(totalDebits, currency)}</TextComponent>
        </div>
        <div className="flex gap-2 justify-between">
            <TextComponent>{_("Total Credit")}</TextComponent>
            <TextComponent>{formatCurrency(totalCredits, currency)}</TextComponent>
        </div>
        {total !== 0 && <div className="flex gap-2 justify-between">
            <TextComponent>{_("Difference")}</TextComponent>
            <Tooltip>
                <TooltipTrigger asChild>
                    <Button type='button' variant='link' className="p-0 text-ink-red-3 underline h-fit" role='button' onClick={onAddRow}>
                        <TextComponent className='text-ink-red-3'>{formatCurrency(total, currency)}</TextComponent>
                    </Button>
                </TooltipTrigger>
                <TooltipContent>
                    {_("Add a row with the difference amount")}
                </TooltipContent>
            </Tooltip>
        </div>}

    </div>

}



export default RecordBankEntryModalContent
