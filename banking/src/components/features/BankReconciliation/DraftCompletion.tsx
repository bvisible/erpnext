//// Neoffice — added file (no upstream equivalent). The entry made from a scanned ticket waits as a draft until its bank line
//// arrives. The bank entry window opens on it with its own rows: this file holds what the server answers about it, the one
//// message line above the table (the bank against the ticket, the dates when they differ, the rest left open) and the
//// documents already attached to the ticket.
import { FileIcon, Lightbulb } from "lucide-react"
import { Checkbox } from "@/components/ui/checkbox"
import { HoverCard, HoverCardContent, HoverCardTrigger } from "@/components/ui/hover-card"
import { formatDate } from "@/lib/date"
import { formatCurrency } from "@/lib/numbers"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"
import { JournalEntryAccount } from "@/types/Accounts/JournalEntryAccount"

/** What get_draft_je_difference answers: the draft entry's own rows (their VAT already cut: `skip_vat`) and one more row for
 * the difference, on the account it goes to by default. */
export interface DraftCompletion {
	journal_entry: string
	difference: number
	bank_amount: number
	entry_amount: number
	currency: string
	entries: Partial<JournalEntryAccount>[]
	difference_entry: Partial<JournalEntryAccount> | null
	cheque_no?: string
	voucher_type?: string
	user_remark?: string
	posting_date?: string
	cheque_date?: string
	attachments?: { file_name: string, file_url: string }[]
	can_complete: boolean
}

interface NoticeProps {
	draft: DraftCompletion
	/** the date of the bank line */
	bankDate?: string
	keepOpen: boolean
	onKeepOpenChange: (keepOpen: boolean) => void
}

export const DraftCompletionNotice = ({ draft, bankDate, keepOpen, onKeepOpenChange }: NoticeProps) => {

	const same = draft.difference === 0
	// the ticket's own date is not the date of the bank line: said on the message line
	const datesDiffer = !!draft.posting_date && draft.posting_date !== bankDate

	return (
		<div className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border px-3 py-2 text-base",
			!draft.can_complete ? "border-outline-red-2 bg-surface-red-1 text-ink-red-4"
				: same ? "border-outline-green-2 bg-surface-green-1 text-ink-green-4"
					: "border-outline-amber-2 bg-surface-amber-1 text-ink-amber-4")}>
			<span className="font-medium">
				{!draft.can_complete
					? _("This entry has several lines on the bank account: it cannot be completed with a difference here.")
					: same
						? _("The bank line and the ticket {0} are the same sum ({1}).", [draft.journal_entry, formatCurrency(draft.bank_amount, draft.currency) ?? ""])
						: _("The bank line is {0} against {1} on the ticket {2}.", [formatCurrency(draft.bank_amount, draft.currency) ?? "", formatCurrency(draft.entry_amount, draft.currency) ?? "", draft.journal_entry])}
			</span>
			{datesDiffer && (
				<span className="font-medium">{_("Ticket of {0}, bank on {1}.", [formatDate(draft.posting_date), formatDate(bankDate)])}</span>
			)}
			{draft.difference > 0 && draft.can_complete && (
				<label className="text-ink-gray-8 flex items-center gap-2">
					<Checkbox checked={keepOpen} onCheckedChange={(checked) => onKeepOpenChange(checked === true)} />
					<span>{_("Or leave the rest of the bank line open: it pays another ticket")}</span>
				</label>
			)}
			<HoverCard openDelay={80} closeDelay={150}>
				<HoverCardTrigger asChild>
					<button type="button" aria-label={_("Explanations")} className="text-ink-gray-5 hover:text-ink-gray-8 focus-visible:shadow-focus-gray ms-auto rounded-full p-1 focus-visible:outline-none">
						<Lightbulb className="size-4" />
					</button>
				</HoverCardTrigger>
				<HoverCardContent side="bottom" align="end" className="flex w-96 flex-col gap-2 text-sm leading-snug">
					<p>{_("The table comes with the rows of the ticket. Check the dates, settle the difference with the bank line if there is one, then validate: the entry is submitted and reconciled.")}</p>
					<p>
						{datesDiffer
							? _("The bank paid on {1}, after the date {0} of the ticket: the entry is booked at the date of the bank (the value date) and the date of the ticket stays as the reference date. Change either date here if needed.", [formatDate(draft.posting_date), formatDate(bankDate)])
							: _("The dates are those of the bank line: change them here if the entry must carry another one.")}
					</p>
					{!same && draft.can_complete && (
						<p>{_("Either the difference is booked: it is the last row of the table, on the account of the ticket, and you may change its amount or account (the VAT of the added rows is cut as the rule of their account says). Add a row for another expense of the same payment.")}</p>
					)}
					{keepOpen && <p>{_("The entry is validated for its own sum. The rest of the bank line stays to be matched with the next ticket.")}</p>}
				</HoverCardContent>
			</HoverCard>
		</div>
	)
}

/** The documents already attached to the ticket, beside the zone where another one is dropped. */
export const DraftAttachments = ({ draft }: { draft: DraftCompletion }) => {

	if (!draft.attachments?.length) return null

	return (
		<div className="flex flex-wrap gap-3">
			{draft.attachments.map((file) => (
				<a key={file.file_url} href={file.file_url} target="_blank" rel="noopener noreferrer" title={file.file_name}
					className="hover:bg-surface-gray-1 flex w-40 flex-col gap-1 rounded-md border p-1 text-xs">
					{/\.(jpe?g|png|gif|webp)$/i.test(file.file_url)
						? <img src={file.file_url} alt={file.file_name} className="h-32 w-full rounded object-cover object-top" />
						: <div className="flex h-32 items-center justify-center"><FileIcon className="text-ink-gray-5 size-8" /></div>}
					<span className="truncate">{file.file_name}</span>
				</a>
			))}
		</div>
	)
}
