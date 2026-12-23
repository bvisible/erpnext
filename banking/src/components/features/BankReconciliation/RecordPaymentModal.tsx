import { useAtom } from "jotai"
import { bankRecRecordPaymentModalAtom } from "./bankRecAtoms"
import { Dialog, DialogContent, DialogTitle, DialogDescription, DialogHeader } from "@/components/ui/dialog"
import { ModalContentFallback } from "@/components/ui/modal-content-fallback"
import _ from "@/lib/translate"
import { lazy, Suspense } from "react"

const RecordPaymentModalContent = lazy(() => import('./RecordPaymentModalContent'))

const RecordPaymentModal = () => {
	const [isOpen, setIsOpen] = useAtom(bankRecRecordPaymentModalAtom)

	return (
		<Dialog open={isOpen} onOpenChange={setIsOpen}>
			{/* //// Neoffice — 95vw went past the window on the right as soon as a column was wide: one width, bounded */}
			<DialogContent className='neoffice-work w-[min(92vw,1300px)] sm:max-w-[min(92vw,1300px)]'>
				<DialogHeader>
					<DialogTitle>{_("Record Payment")}</DialogTitle>
					<DialogDescription>
						{_("Record a payment entry against a customer or supplier")}
					</DialogDescription>
				</DialogHeader>
				{isOpen && (
					<Suspense fallback={<ModalContentFallback />}>
						<RecordPaymentModalContent />
					</Suspense>
				)}
			</DialogContent>
		</Dialog>
	)
}

export default RecordPaymentModal
