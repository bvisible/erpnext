//// Neoffice — added file (no upstream equivalent). ERPNext posts the entry as soon as the form is sent. Here the server first
//// answers what it is about to book, with the VAT taken out of each amount as the rule of its account says, and nothing is
//// written until the person confirms. The switch takes the VAT cut away for this entry alone.
import { Paperclip } from "lucide-react"
import { useEffect, useRef } from "react"
import { FrappeError } from "frappe-react-sdk"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { DialogFooter } from "@/components/ui/dialog"
import ErrorBanner from "@/components/ui/error-banner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDate } from "@/lib/date"
import { formatCurrency } from "@/lib/numbers"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"

/** What preview_bank_entry_with_vat answers: the entry as it would be booked, nothing saved. */
export interface JournalEntryPreviewData {
	voucher_type: string
	company: string
	posting_date: string
	cheque_date: string
	cheque_no: string
	user_remark: string
	accounts: {
		account: string
		debit: number
		credit: number
		party_type?: string
		party?: string
		user_remark?: string
		cost_center?: string
		_is_vat_line?: boolean
		_is_bank_account?: boolean
	}[]
	total_debit: number
	total_credit: number
	is_balanced: boolean
	currency: string
}

interface Props {
	preview: JournalEntryPreviewData
	files: File[]
	vatDisabled: boolean
	loading: boolean
	error?: FrappeError | null
	onVatToggle: VoidFunction
	onEdit: VoidFunction
	onConfirm: VoidFunction
}

const JournalEntryPreview = ({ preview, files, vatDisabled, loading, error, onVatToggle, onEdit, onConfirm }: Props) => {

	const hasVatLines = preview.accounts.some((row) => row._is_vat_line)

	// it takes the place of the form in the same window, which on a phone was read down to its button: it is read from the top
	const top = useRef<HTMLDivElement>(null)
	useEffect(() => {
		top.current?.closest('[data-slot="dialog-content"]')?.scrollTo(0, 0)
	}, [])

	const fact = (label: string, value: string, wide = false) => (
		<div className={wide ? "col-span-2 min-w-0" : "min-w-0"}>
			<span className="text-ink-gray-5">{label}</span> <span className="text-ink-gray-8 break-words">{value}</span>
		</div>
	)

	return (
		<div ref={top} className="flex flex-col gap-4">
			{error && <ErrorBanner error={error} />}
			<div className="bg-surface-gray-1 grid grid-cols-2 gap-x-4 gap-y-2 rounded-md p-4 text-base">
				{fact(_("Voucher Type"), _(preview.voucher_type))}
				{fact(_("Company"), preview.company)}
				{fact(_("Posting Date"), formatDate(preview.posting_date))}
				{fact(_("Reference Date"), formatDate(preview.cheque_date))}
				{fact(_("Reference No"), preview.cheque_no, true)}
				{files.length > 0 && (
					<div className="col-span-2 flex flex-wrap items-center gap-2">
						<span className="text-ink-gray-5">{_("Attachments")}</span>
						{files.map((file) => (
							<Badge key={file.name} variant="outline" size="md"><Paperclip className="size-3" /> {file.name}</Badge>
						))}
					</div>
				)}
			</div>

			<div className="flex flex-col gap-2">
				<h3 className="text-base font-semibold">{_("Accounting Entries")}</h3>
				{/* on a phone each account is a block with its amount, and an empty column says nothing (neoffice.css, .neoffice-rows) */}
				<Table className="neoffice-rows min-w-[760px]">
					<TableHeader>
						<TableRow>
							<TableHead>{_("Account")}</TableHead>
							<TableHead>{_("Party")}</TableHead>
							<TableHead>{_("Cost Center")}</TableHead>
							<TableHead>{_("Remarks")}</TableHead>
							<TableHead className="text-end">{_("Debit")}</TableHead>
							<TableHead className="text-end">{_("Credit")}</TableHead>
						</TableRow>
					</TableHeader>
					<TableBody>
						{preview.accounts.map((row, index) => (
							<TableRow key={index} className={cn(row._is_vat_line && "bg-surface-blue-1", row._is_bank_account && "bg-surface-gray-1")}>
								<TableCell>
									<div className="flex items-center gap-2">
										{row.account}
										{row._is_vat_line && <Badge theme="blue">{_("VAT")}</Badge>}
										{row._is_bank_account && <Badge theme="gray">{_("Bank")}</Badge>}
									</div>
								</TableCell>
								<TableCell data-label={_("Party")} data-empty={row.party_type && row.party ? undefined : ""}>{row.party_type && row.party ? `${_(row.party_type)}: ${row.party}` : "-"}</TableCell>
								<TableCell data-label={_("Cost Center")} data-empty={row.cost_center ? undefined : ""}>{row.cost_center || "-"}</TableCell>
								<TableCell data-label={_("Remarks")} data-empty={row.user_remark ? undefined : ""} className="text-ink-gray-5 max-w-64 truncate" title={row.user_remark || undefined}>{row.user_remark || "-"}</TableCell>
								<TableCell data-label={_("Debit")} data-empty={row.debit > 0 ? undefined : ""} className="font-numeric text-end">{row.debit > 0 ? formatCurrency(row.debit, preview.currency) : "-"}</TableCell>
								<TableCell data-label={_("Credit")} data-empty={row.credit > 0 ? undefined : ""} className="font-numeric text-end">{row.credit > 0 ? formatCurrency(row.credit, preview.currency) : "-"}</TableCell>
							</TableRow>
						))}
						<TableRow className="font-semibold">
							<TableCell colSpan={4} className="text-end">{_("Total")}</TableCell>
							<TableCell data-label={_("Debit")} className="font-numeric text-end">{formatCurrency(preview.total_debit, preview.currency)}</TableCell>
							<TableCell data-label={_("Credit")} className="font-numeric text-end">{formatCurrency(preview.total_credit, preview.currency)}</TableCell>
						</TableRow>
					</TableBody>
				</Table>
				{!preview.is_balanced && (
					<p className="border-outline-red-2 bg-surface-red-1 text-ink-red-4 rounded-md border p-2 text-base" role="alert">
						{_("Warning: The journal entry is not balanced. Debit and credit totals must be equal.")}
					</p>
				)}
			</div>

			<DialogFooter className="sm:justify-between">
				<div>
					{(hasVatLines || vatDisabled) && (
						<Button type="button" size="md" variant="outline" disabled={loading} onClick={onVatToggle}>
							{vatDisabled ? _("With VAT") : _("Remove VAT")}
						</Button>
					)}
				</div>
				<div className="flex gap-2 max-md:flex-col-reverse">
					<Button type="button" size="md" variant="outline" disabled={loading} onClick={onEdit}>{_("Edit")}</Button>
					<Button type="button" size="md" disabled={loading || !preview.is_balanced} onClick={onConfirm}>
						{loading ? _("Submitting...") : _("Confirm and Submit")}
					</Button>
				</div>
			</DialogFooter>
		</div>
	)
}

export default JournalEntryPreview
