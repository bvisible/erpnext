import { useAtom } from "jotai"
import { bankRecDraftCompletionAtom, bankRecRecordJournalEntryModalAtom } from "./bankRecAtoms" //// Neoffice — a draft entry can be completed here (DraftCompletion.tsx)
import { Dialog, DialogContent, DialogTitle, DialogDescription, DialogHeader } from "@/components/ui/dialog"
import { ModalContentFallback } from "@/components/ui/modal-content-fallback"
import _ from "@/lib/translate"
import { lazy, Suspense } from "react"

const RecordBankEntryModalContent = lazy(() => import('./BankEntryModalContent'))

const BankEntryModal = () => {
	const [isOpen, setIsOpen] = useAtom(bankRecRecordJournalEntryModalAtom)
	//// Neoffice — the same window completes the draft entry of a scanned ticket: closing it forgets that entry, or the next
	//// plain bank entry would open on it.
	const [completing, setCompleting] = useAtom(bankRecDraftCompletionAtom)
	const onOpenChange = (open: boolean) => {
		setIsOpen(open)
		if (!open) setCompleting(null)
	}

	return (
		<Dialog open={isOpen} onOpenChange={onOpenChange}>
			{/* //// Neoffice — 95vw went past the window on the right as soon as a column was wide: one width, bounded */}
			<DialogContent className='neoffice-work w-[min(92vw,1300px)] sm:max-w-[min(92vw,1300px)]'>
				<DialogHeader>
					{/* //// Neoffice — said apart for a ticket; its explanation is behind the bulb of the message line (screen readers keep it here) */}
					<DialogTitle>{completing ? _("Reconcile the entry of the ticket") : _("Bank Entry")}</DialogTitle>
					<DialogDescription className={completing ? 'sr-only' : undefined}>
						{completing
							? _("The table comes with the rows of the ticket. Check the dates, settle the difference with the bank line if there is one, then validate: the entry is submitted and reconciled.")
							: _("Record a journal entry for expenses, income or split transactions.")}
					</DialogDescription>
				</DialogHeader>
				{isOpen && (
					<Suspense fallback={<ModalContentFallback />}>
						<RecordBankEntryModalContent />
					</Suspense>
				)}
			</DialogContent>
		</Dialog>
	)
}

export default BankEntryModal
