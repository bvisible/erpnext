//// Neoffice — added file (no upstream equivalent). The bank to reconcile, chosen in ONE selector at the top left of the page (Daniel,
//// 11.11: what matters is the list below). ERPNext's row of cards (BankPicker.tsx) takes a third of the head of the page and is not
//// used here. The logo and the name are on one line, the account of the books under it; with a single account it is only a label.
import { useAtom } from "jotai"
import { Check, ChevronDown, LandmarkIcon } from "lucide-react"
import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import ErrorBanner from "@/components/ui/error-banner"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { useTheme } from "@/components/ui/theme-provider"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"
import { SelectedBank, selectedBankAccountAtom } from "./bankRecAtoms"
import { useGetBankAccounts, useGetUnreconciledTransactions } from "./utils"

const LOGOS = "/assets/erpnext/images/bank-logos"

const BankLabel = ({ bank }: { bank: SelectedBank }) => {
    const { themeValue } = useTheme()
    return (
        <span className="flex min-w-0 items-center gap-2 text-start">
            {bank.logo
                ? <img src={`${LOGOS}/${themeValue === 'Dark' ? (bank.logoDark ?? bank.logo) : bank.logo}`} alt={bank.bank || bank.name || ''}
                    className={cn("shrink-0 object-contain", bank.darkModeInvert && 'dark:invert dark:brightness-0', bank.logoClassName, "h-auto max-h-5 w-auto max-w-16")} />
                : bank.logo_mark
                    ? <img src={`${LOGOS}/${bank.logo_mark}`} alt="" className="size-5 shrink-0" />
                    : <LandmarkIcon className="size-4.5 shrink-0" />}
            <span className="flex min-w-0 flex-col gap-0.5">
                <span className="truncate text-sm font-medium text-ink-gray-8">{bank.account_name}</span>
                <span title={_("GL Account")} className="truncate text-xs text-ink-gray-5">{bank.account}</span>
            </span>
        </span>
    )
}

const BankSelect = ({ className }: { className?: string }) => {
    const [selectedBank, setSelectedBank] = useAtom(selectedBankAccountAtom)
    const { mutate } = useGetUnreconciledTransactions()
    const { banks, isLoading, error } = useGetBankAccounts()
    const [open, setOpen] = useState(false)

    // The account follows the list of the company on screen, however the list came (a list already in the cache has no onSuccess): an
    // account of this company is kept, else the only one, else the default one, else none. ERPNext takes the first of the list when none
    // is the default; a person would reconcile a bank she did not choose.
    useEffect(() => {
        if (isLoading || error) return
        setSelectedBank((current) => {
            // the selection kept between visits may be an older copy of the bank (without its logo): the one of the list is taken
            const listed = current && banks.find((bank) => bank.name === current.name)
            if (listed) return JSON.stringify(listed) === JSON.stringify(current) ? current : listed
            if (banks.length === 1) return banks[0]
            return banks.find((bank) => bank.is_default) ?? null
        })
    }, [banks, isLoading, error, setSelectedBank])

    if (isLoading) return null
    if (error) return <ErrorBanner error={error} />

    const box = cn("h-11 max-w-80 min-w-56 justify-between gap-2 px-2.5", className)
    const content = selectedBank
        ? <BankLabel bank={selectedBank} />
        : <span className="text-sm text-ink-gray-5">{banks.length === 0 ? _("No bank accounts found") : _("Select a bank account")}</span>

    if (banks.length <= 1) {
        return <div className={cn("flex items-center rounded-md border border-outline-gray-2 bg-surface-cards", box)}>{content}</div>
    }

    const choose = (bank: SelectedBank) => {
        setSelectedBank(bank)
        mutate()
        setOpen(false)
    }

    return (
        <Popover open={open} onOpenChange={setOpen}>
            <PopoverTrigger asChild>
                <Button variant="outline" role="combobox" aria-expanded={open} className={box}>
                    {content}
                    <ChevronDown className="text-ink-gray-4" />
                </Button>
            </PopoverTrigger>
            <PopoverContent align="start" className="flex w-80 max-w-[90vw] flex-col gap-0.5 p-1">
                {banks.map((bank) => (
                    <button
                        key={bank.name}
                        type="button"
                        title={_("Select {0}", [bank.account_name ?? ''])}
                        onClick={() => choose(bank)}
                        className={cn("flex w-full items-center justify-between gap-2 rounded-sm px-2 py-1.5 hover:bg-surface-gray-2", selectedBank?.name === bank.name && "bg-surface-gray-2")}
                    >
                        <BankLabel bank={bank} />
                        {selectedBank?.name === bank.name && <Check className="size-4 shrink-0" />}
                    </button>
                ))}
            </PopoverContent>
        </Popover>
    )
}

export default BankSelect
