//// Neoffice — added file (no upstream equivalent). The figures of the bank on ONE line under its selector (Daniel, 05.11 and 11.11:
//// « il faut optimiser la place au sommet »), in place of ERPNext's panel of six rows (BankBalance.tsx, whose form to type the balance
//// of the statement is opened from here). Each figure says behind its lightbulb where it comes from; the block on the right says what is
//// left to deal with, in and out apart. On a phone what is left and the difference stay, the other figures unfold under them.
import { useAtomValue, useSetAtom } from "jotai"
import { useFrappeGetDocCount } from "frappe-react-sdk"
import { ChevronDown, Edit } from "lucide-react"
import { useMemo, useState, type ReactNode } from "react"
import InfoHint, { MANUAL } from "@/components/features/StatementImports/InfoHint"
import { Dialog, DialogContent } from "@/components/ui/dialog"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { getCompanyCurrency } from "@/lib/company"
import { formatDate } from "@/lib/date"
import { flt, formatCurrency } from "@/lib/numbers"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"
import { BankTransaction } from "@/types/Accounts/BankTransaction"
import { ClosingBalanceForm } from "./BankBalance"
import { bankRecClosingBalanceAtom, bankRecDateAtom, selectedBankAccountAtom } from "./bankRecAtoms"
import { useGetAccountClosingBalance, useGetAccountClosingBalanceAsPerStatement, useGetAccountOpeningBalance, useGetUnreconciledTransactions } from "./utils"

const VALUE = "font-numeric text-base font-semibold tabular-nums text-ink-gray-8"

const Figure = ({ label, title, info, loading, children, className }: { label: string, title?: string, info: ReactNode, loading?: boolean, children: ReactNode, className?: string }) => (
    <div className={cn("flex flex-col gap-0.5 md:px-2 md:py-1", className)}>
        <div className="flex items-start gap-1">
            <span className="neoffice-legend whitespace-nowrap text-xs">{label}</span>
            <InfoHint small side="bottom" href={MANUAL.figures} width="w-96">
                {title && <span className="text-base font-medium">{title}</span>}
                {info}
            </InfoHint>
        </div>
        {loading ? <Skeleton className="h-4 w-28 rounded-sm" /> : children}
    </div>
)

const BalanceStrip = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)
    const [unfolded, setUnfolded] = useState(false)
    if (!bankAccount) return null
    return (
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 max-md:items-start max-md:gap-x-4">
            <div className={cn("flex min-w-0 flex-1 flex-wrap items-start gap-x-6 gap-y-1 md:border-e md:pe-6 max-md:order-last max-md:gap-y-2 max-md:grid max-md:basis-full max-md:grid-cols-2 max-md:gap-x-4", !unfolded && "max-md:hidden")}>
                <Opening />
                <ClosingSystem />
                <ClosingStatement />
                <span className="contents max-md:hidden"><Difference /></span>
            </div>
            <LeftToDo />
            <Unfold open={unfolded} onClick={() => setUnfolded((current) => !current)} />
        </div>
    )
}

/** On a phone: the difference, which shows the figures it comes from. */
const Unfold = ({ open, onClick }: { open: boolean, onClick: VoidFunction }) => {
    const { difference, currency } = useDifference()
    return (
        <button type="button" aria-expanded={open} onClick={onClick} className="flex flex-col items-end gap-1 text-end md:hidden">
            <span className="flex items-center gap-1 text-xs text-ink-gray-6">{_("Difference")}<ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} /></span>
            <span className={cn(VALUE, difference !== 0 && "text-ink-red-3")}>{formatCurrency(difference, currency)}</span>
        </button>
    )
}

const useCurrency = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)
    return bankAccount?.account_currency ?? getCompanyCurrency(bankAccount?.company ?? '')
}

const Opening = () => {
    const currency = useCurrency()
    const { data, isLoading } = useGetAccountOpeningBalance()
    return (
        <Figure label={_("Opening")} title={_("Opening Balance")} loading={isLoading} className="min-w-32"
            info={<span>{_("Calculated the same way, the day before the period starts.")}</span>}>
            <span className={VALUE}>{formatCurrency(flt(data?.message, 2), currency)}</span>
        </Figure>
    )
}

const ClosingSystem = () => {
    const currency = useCurrency()
    const { data, isLoading } = useGetAccountClosingBalance()
    return (
        <Figure label={`${_("Closing")} · ${_("System")}`} title={_("Closing balance as per system")} loading={isLoading} className="min-w-36"
            info={<>
                <span>{_("This is what the system expects the closing balance to be in your bank statement.")}</span>
                <span>{_("It takes into account all the transactions that have been posted and subtracts the transactions that have not cleared yet.")}</span>
                <span>{_("If your bank statement shows a different closing balance, it is because all transactions have not reconciled yet.")}</span>
                <span>{_("For more information, open the {0} menu below, then {1}.", [_("Reports"), _("Bank Reconciliation Statement")])}</span>
            </>}>
            <span className={VALUE}>{formatCurrency(flt(data?.message, 2), currency)}</span>
        </Figure>
    )
}

const ClosingStatement = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)
    const currency = useCurrency()
    const dates = useAtomValue(bankRecDateAtom)
    const setValue = useSetAtom(bankRecClosingBalanceAtom(bankAccount?.name ?? ''))
    const [isOpen, setIsOpen] = useState(false)

    const { data, isLoading } = useGetAccountClosingBalanceAsPerStatement({
        onSuccess: (answer) => {
            if (answer?.message?.balance) {
                setValue({ value: answer.message.balance, stringValue: answer.message.balance.toString() })
            }
        }
    })
    const statement = data?.message
    // formatted apart: a string literal inside the arguments of _() is read by the extractor as its CONTEXT
    const statementDay = formatDate(statement?.date ?? '', 'Do MMM YYYY')

    return (
        <Figure label={`${_("Closing")} · ${_("Statement")}`} title={_("Closing Balance as per statement")} loading={isLoading} className="min-w-36"
            info={<span>{statement?.source === "file"
                ? _("From the statement file imported, as of {0}.", [statementDay])
                : statement?.source === "typed"
                    ? _("Typed by hand.")
                    : _("Not known yet: click the figure to enter it.")}</span>}>
            <span className="flex items-baseline gap-2 max-md:flex-wrap">
                <Tooltip>
                    <TooltipTrigger asChild>
                        <button type="button" onClick={() => setIsOpen(true)}
                            className={cn(VALUE, "flex cursor-pointer items-center gap-3 whitespace-nowrap p-0 underline underline-offset-6")}>
                            {statement?.date ? formatCurrency(flt(statement.balance, 2), currency) : _("Set")}
                            <Edit className="size-4" />
                        </button>
                    </TooltipTrigger>
                    <TooltipContent>{_("Click to set the closing balance as per statement")}</TooltipContent>
                </Tooltip>
                {statement?.date && statement.date !== dates.toDate && <span className="whitespace-nowrap text-xs font-medium text-ink-red-3">{_("As of {0}", [statementDay])}</span>}
            </span>
            <Dialog open={isOpen} onOpenChange={setIsOpen}>
                <DialogContent className="min-w-xl">
                    <ClosingBalanceForm defaultBalance={statement?.balance ?? 0} date={dates.toDate} bankAccount={bankAccount} onClose={() => setIsOpen(false)} />
                </DialogContent>
            </Dialog>
        </Figure>
    )
}

const useDifference = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)
    const currency = useCurrency()
    const { data, isLoading } = useGetAccountClosingBalance()
    const value = useAtomValue(bankRecClosingBalanceAtom(bankAccount?.name ?? ''))
    return { difference: flt(value.value - (data?.message ?? 0), 2), currency, isLoading }
}

const Difference = () => {
    const { difference, currency, isLoading } = useDifference()
    return (
        <Figure label={_("Difference")} className="min-w-32" info={<span>{_("Statement minus system.")}</span>} loading={isLoading}>
            <span className={cn(VALUE, difference !== 0 && "text-ink-red-3")}>{formatCurrency(difference, currency)}</span>
        </Figure>
    )
}

/** What is left: the amounts in and out, how many lines are reconciled, and a thin bar under them. */
const LeftToDo = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)
    const currency = useCurrency()
    const dates = useAtomValue(bankRecDateAtom)
    const { data: total } = useFrappeGetDocCount<BankTransaction>('Bank Transaction', [
        ["bank_account", "=", bankAccount?.name ?? ''],
        ['docstatus', '=', 1],
        ['date', '<=', dates?.toDate],
        ['date', '>=', dates?.fromDate]
    ], false, undefined, { revalidateOnFocus: false })
    const { data: unreconciled } = useGetUnreconciledTransactions()

    // the sum of the lines the list below shows, in and out apart
    const { deposits, withdrawals } = useMemo(() => {
        let deposits = 0
        let withdrawals = 0
        for (const line of unreconciled?.message ?? []) {
            const left = flt(line.unallocated_amount ?? (line.deposit || line.withdrawal), 2)
            if (flt(line.deposit) > 0) deposits += left
            else withdrawals += left
        }
        return { deposits, withdrawals }
    }, [unreconciled])

    const reconciled = (total ?? 0) - (unreconciled?.message?.length ?? 0)
    return (
        <div className="flex min-w-60 flex-col gap-0.5 max-md:min-w-0 max-md:flex-1 md:px-2 md:py-1">
            <div className="flex items-baseline justify-between gap-3">
                <span className="neoffice-legend text-xs">{_("Still to deal with")}</span>
                <span className="whitespace-nowrap text-xs text-ink-gray-5">{reconciled} / {total ?? 0} {_("reconciled")}</span>
            </div>
            <span className="font-numeric text-sm font-semibold tabular-nums text-ink-gray-8 *:whitespace-nowrap">
                <span>+{formatCurrency(deposits, currency)}</span> <span className="text-ink-gray-5">·</span> <span>−{formatCurrency(withdrawals, currency)}</span>
            </span>
            <Progress value={(total ? reconciled / total : 0) * 100} max={100} size="sm" className="mt-0.5" />
        </div>
    )
}

export default BalanceStrip
