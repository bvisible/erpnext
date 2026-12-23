//// Neoffice — added file (no upstream equivalent). The right column of the reconciliation, « Match or Create ». On a phone there is room
//// for one column: the list of the lines has the screen, and the line one taps opens this pane over it, under the bar of the menu, with
//// « Back » and the line it is about (its date, its text, its amount) at the top. The back button of the phone closes it. Dealing with a
//// line takes the person to the next one, here as beside the list.
import { useAtom, useAtomValue } from "jotai"
import { ArrowDownRight, ArrowUpRight, ChevronLeftIcon } from "lucide-react"
import { useCallback, type ReactNode } from "react"
import { useBackButton } from "@/hooks/useBackButton"
import { useIsMobile } from "@/hooks/use-mobile"
import { getCompanyCurrency } from "@/lib/company"
import { formatDate } from "@/lib/date"
import { formatCurrency } from "@/lib/numbers"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"
import { bankRecSelectedTransactionAtom, selectedBankAccountAtom } from "./bankRecAtoms"
import { UnreconciledTransaction, useIsTransactionWithdrawal } from "./utils"

const LinePane = ({ children }: { children: ReactNode }) => {
    const bank = useAtomValue(selectedBankAccountAtom)
    const [lines, setLines] = useAtom(bankRecSelectedTransactionAtom(bank?.name || ''))
    const isPhone = useIsMobile()

    const toList = useCallback(() => setLines([]), [setLines])
    const back = useBackButton(isPhone && lines.length > 0, toList)

    return (
        // @container and min-w-0: the three buttons at the top of this column fit its width (OptionsForSingleTransaction)
        <div className={cn("neoffice-line @container flex min-h-0 min-w-0 flex-1 flex-col px-1",
            lines.length > 0
                ? "max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:top-(--neoffice-bar,0px) max-md:z-20 max-md:bg-surface-white max-md:px-4 max-md:pb-3"
                : "max-md:hidden")}>
            <div className="flex shrink-0 flex-col gap-2 border-b border-outline-gray-1 pb-2 md:hidden">
                <button type="button" onClick={back} className="-ms-1 flex h-11 w-fit items-center gap-1 pe-3 text-base font-medium text-ink-gray-7">
                    <ChevronLeftIcon className="size-5 rtl:rotate-180" />
                    {_("Back")}
                </button>
                {lines.length === 1 && <Line line={lines[0]} />}
            </div>
            {children}
        </div>
    )
}

const Line = ({ line }: { line: UnreconciledTransaction }) => {
    const bank = useAtomValue(selectedBankAccountAtom)
    const { amount, isWithdrawal } = useIsTransactionWithdrawal(line)
    const currency = line.currency ?? bank?.account_currency ?? getCompanyCurrency(bank?.company ?? '')

    return (
        <div className="flex items-start justify-between gap-3">
            <div className="flex min-w-0 flex-col gap-0.5">
                <span className="text-xs text-ink-gray-6">{formatDate(line.date)}</span>
                <span className="line-clamp-2 text-sm text-ink-gray-8 wrap-anywhere">{line.description}</span>
            </div>
            <div className="flex shrink-0 items-center gap-1">
                {isWithdrawal ? <ArrowUpRight className="size-4 text-ink-red-3" /> : <ArrowDownRight className="size-4 text-ink-green-3" />}
                <span className="font-numeric text-base font-semibold tabular-nums text-ink-gray-8">{formatCurrency(amount, currency)}</span>
            </div>
        </div>
    )
}

export default LinePane
