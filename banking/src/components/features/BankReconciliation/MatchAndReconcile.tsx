import { useAtom, useAtomValue, useSetAtom } from "jotai"
import { bankRecAmountFilter, bankRecDateAtom, bankRecDraftCompletionAtom, bankRecImportFilterAtom, bankRecTabAtom, bankRecRecordJournalEntryModalAtom, bankRecRecordPaymentModalAtom, bankRecSelectedTransactionAtom, bankRecTransactionTypeFilter, bankRecTransferModalAtom, selectedBankAccountAtom } from "./bankRecAtoms" //// Neoffice — the atoms of our cards added
import { H4 } from "@/components/ui/typography"
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type RefObject } from "react" //// Neoffice — the hooks of our list added
import { getCompanyCurrency } from "@/lib/company"
import ErrorBanner from "@/components/ui/error-banner"
import { Separator } from "@/components/ui/separator"
import LinePane from "./LinePane" //// Neoffice — added: the second column, which has the screen on a phone
import Fuse from 'fuse.js'
import { getSearchResults, LinkedPayment, UnreconciledTransaction, useGetRuleForTransaction, useGetUnreconciledTransactions, useGetVouchersForTransaction, useIsTransactionWithdrawal, useReconcileTransaction, useTransactionSearch } from "./utils"
import { Input } from "@/components/ui/input"
import { AlertCircleIcon, ArrowDownRight, ArrowRightIcon, ArrowRightLeft, ArrowUpRight, BadgeCheck, ChevronDown, DollarSign, Landmark, LandmarkIcon, ListIcon, Loader2, Receipt, ReceiptIcon, Search, User, XCircle, ZapIcon } from "lucide-react"
import { cn } from "@/lib/utils"
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from "@/components/ui/dropdown-menu"
import { Button } from "@/components/ui/button"
import CurrencyInput from 'react-currency-input-field'
import { getCurrencySymbol } from "@/lib/currency"
import { useVirtualizer } from '@tanstack/react-virtual'
import { formatDate } from "@/lib/date"
import { Badge } from "@/components/ui/badge"
import { flt, formatCurrency, getCurrencyFormatInfo, getCurrencyPrecision, readDecimalComma } from "@/lib/numbers" //// Neoffice — readDecimalComma
import { Tooltip, TooltipTrigger, TooltipContent, TooltipProvider } from "@/components/ui/tooltip"
import { Skeleton } from "@/components/ui/skeleton"
import { slug } from "@/lib/frappe"
import _ from "@/lib/translate"
import { Card, CardAction, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import TransferModal from "./TransferModal"
import BankEntryModal from "./BankEntryModal"
import RecordPaymentModal from "./RecordPaymentModal"
import SelectedTransactionsTable from "./SelectedTransactionsTable"
import MatchFilters from "./MatchFilters"
import { useHotkeys } from "react-hotkeys-hook"
import { KeyboardMetaKeyIcon } from "@/components/ui/keyboard-keys"
import { Kbd, KbdGroup } from "@/components/ui/kbd"
import { useFrappeGetCall } from "frappe-react-sdk"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
//// Neoffice — added: what a line left by an import needs from a person (the gap, the invoices it settles), the drafts, the bank file
//// the lines come from, and the deposit of a statement (XML or PDF)
import { FileEditIcon, XIcon } from "lucide-react"
import { depositStatement } from "@/components/features/StatementImports/depositStatement"
import GapDecisionCard from "@/components/features/StatementImports/GapDecisionCard"
import LineInvoicesCard from "@/components/features/StatementImports/LineInvoicesCard"
import { VOUCHERS_ANCHOR } from "@/components/features/StatementImports/MatchingVouchersHint"
import { useLinesToDecide } from "@/components/features/StatementImports/useLinesToDecide"
import { kindLabel } from "@/components/features/StatementImports/utils"
//// Neoffice — added: the question asked before a line is matched with a voucher that says more than it
import VoucherDifferenceModal, { useVoucherDifference, type VoucherDifference } from "./VoucherDifferenceModal"
import { Link } from "react-router"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { InputGroup, InputGroupAddon, InputGroupText } from "@/components/ui/input-group"

const MatchAndReconcile = () => {
    const selectedBank = useAtomValue(selectedBankAccountAtom)

    if (!selectedBank) {
        return <Empty>
            <EmptyMedia>
                <LandmarkIcon />
            </EmptyMedia>
            <EmptyHeader>
                <EmptyTitle>{_("Select a bank account to reconcile")}</EmptyTitle>
            </EmptyHeader>
        </Empty>
    }

    return <>
        <div className="flex min-h-0 flex-1 items-stretch gap-2" >{/* //// Neoffice — gap: the space of space-x stayed beside a column that is out of sight */}
            {/* //// Neoffice — min-w-0: a long reference widened this column and squeezed the other one */}
            <div className="flex min-h-0 min-w-0 flex-1 flex-col">
                <H4 className="shrink-0 text-sm font-medium max-md:sr-only">{_("Unreconciled Transactions")}</H4>
                <UnreconciledTransactions />
            </div>
            <Separator orientation="vertical" className="self-stretch max-md:hidden" />{/* //// Neoffice — one column on a phone */}
            {/* //// Neoffice — LinePane (upstream: a plain column): over the list on a phone */}
            <LinePane>
                <H4 className="shrink-0 text-sm font-medium max-md:sr-only">{_("Match or Create")}</H4>
                <VouchersSection />
            </LinePane>{/* //// Neoffice — see LinePane */}
        </div>
        <TransferModal />
        <BankEntryModal />
        <RecordPaymentModal />
    </>
}

/**
 * TanStack requires `estimateSize` for initial scroll range; `measureElement` on each row sets
 * the real height. The scroll container fills its flex parent rather than taking a pixel
 * height - the virtualizer observes its own rect, so it stays correct across resizes and any
 * layout change above it.
 */
function VirtualizedListBody<T>({
    items,
    getItemKey,
    children,
    estimateSize = 74,
}: {
    items: T[]
    getItemKey: (item: T, index: number) => string | number
    children: (item: T, index: number) => React.ReactNode
    estimateSize?: number
}) {
    const scrollRef = useRef<HTMLDivElement>(null)

    const rowVirtualizer = useVirtualizer({
        count: items.length,
        getScrollElement: () => scrollRef.current,
        estimateSize: () => estimateSize,
        overscan: 8,
        getItemKey: (index) => String(getItemKey(items[index], index)),
    })

    if (items.length === 0) {
        return null
    }

    return (
        <div
            ref={scrollRef}
            className="min-h-0 flex-1 overflow-auto contain-strict"
        >
            <div
                className="relative w-full"
                style={{ height: rowVirtualizer.getTotalSize() }}
            >
                {rowVirtualizer.getVirtualItems().map((virtualRow) => (
                    <div
                        key={virtualRow.key}
                        data-index={virtualRow.index}
                        ref={rowVirtualizer.measureElement}
                        className="absolute top-0 left-0 w-full"
                        style={{ transform: `translateY(${virtualRow.start}px)` }}
                    >
                        {children(items[virtualRow.index], virtualRow.index)}
                    </div>
                ))}
            </div>
        </div>
    )
}

//// Neoffice — added: the same list inside a box that scrolls with what stands above it (the cards of the line). The rows are placed
//// from the top of the list, not of the box, and the distance between the two is measured again when a card opens or grows.
function VirtualizedListInScroller<T>({ items, getItemKey, children, estimateSize, scroller }: {
    items: T[]
    getItemKey: (item: T, index: number) => string | number
    children: (item: T, index: number) => React.ReactNode
    estimateSize: number
    scroller: RefObject<HTMLDivElement | null>
}) {
    const listRef = useRef<HTMLDivElement>(null)
    const [above, setAbove] = useState(0)

    useLayoutEffect(() => {
        const box = scroller.current
        const list = listRef.current
        if (!box || !list) return
        const measure = () => setAbove(Math.round(list.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop))
        measure()
        const observer = new ResizeObserver(measure)
        for (const child of Array.from(box.children)) observer.observe(child)
        return () => observer.disconnect()
    }, [scroller])

    const rowVirtualizer = useVirtualizer({
        count: items.length,
        getScrollElement: () => scroller.current,
        estimateSize: () => estimateSize,
        overscan: 8,
        scrollMargin: above,
        getItemKey: (index) => String(getItemKey(items[index], index)),
    })

    return (
        <div ref={listRef} className="relative w-full" style={{ height: rowVirtualizer.getTotalSize() }}>
            {rowVirtualizer.getVirtualItems().map((virtualRow) => (
                <div
                    key={virtualRow.key}
                    data-index={virtualRow.index}
                    ref={rowVirtualizer.measureElement}
                    className="absolute top-0 left-0 w-full"
                    style={{ transform: `translateY(${virtualRow.start - above}px)` }}
                >
                    {children(items[virtualRow.index], virtualRow.index)}
                </div>
            ))}
        </div>
    )
}

const UnreconciledTransactions = () => {
    const bankAccount = useAtomValue(selectedBankAccountAtom)

    const currency = bankAccount?.account_currency ?? getCompanyCurrency(bankAccount?.company ?? '')
    const currencySymbol = getCurrencySymbol(currency)
    const formatInfo = getCurrencyFormatInfo(currency)
    const groupSeparator = formatInfo.group_sep || ","
    const decimalSeparator = formatInfo.decimal_str || "."

    const inputRef = useRef<HTMLInputElement>(null)

    const { data: unreconciledTransactions, isLoading, error } = useGetUnreconciledTransactions()

    const [typeFilter, setTypeFilter] = useAtom(bankRecTransactionTypeFilter)
    const [amountFilter, setAmountFilter] = useAtom(bankRecAmountFilter)

    const [search, setSearch] = useTransactionSearch()

    //// Neoffice — added: the filter « To decide », the lines of an import whose invoice was recognised but whose sum left a gap. It is
    //// dropped with the last gap decided (nothing left to show, and its button is gone).
    const [toDecideOnly, setToDecideOnly] = useState(false)
    const { lines: toDecide, byBankLine: gapByBankLine } = useLinesToDecide(bankAccount?.name)
    useEffect(() => {
        if (toDecideOnly && toDecide.length === 0) setToDecideOnly(false)
    }, [toDecideOnly, toDecide.length])

    //// Neoffice — added: the file the person comes from (« Process the N that wait » of the bank files tab): only its lines that wait,
    //// until the chip is cleared. Another bank account is another page, so its file is dropped (not on mount: the card sets the
    //// filter just before this tab opens).
    const [importFilter, setImportFilter] = useAtom(bankRecImportFilterAtom)
    const setTab = useSetAtom(bankRecTabAtom)
    const shownAccount = useRef(bankAccount?.name)
    useEffect(() => {
        if (shownAccount.current !== bankAccount?.name) {
            shownAccount.current = bankAccount?.name
            setImportFilter(null)
        }
    }, [bankAccount?.name, setImportFilter])

    const searchIndex = useMemo(() => {

        if (!unreconciledTransactions) {
            return null
        }

        return new Fuse(unreconciledTransactions.message, {
            keys: ['description', 'reference_number'],
            threshold: 0.5,
            includeScore: true
        })
    }, [unreconciledTransactions])

    const results = useMemo(() => {

        //// Neoffice — then only the lines of the file, and only the ones that wait for a decision, when these filters are on
        const found = getSearchResults(searchIndex, search, typeFilter, amountFilter.value, unreconciledTransactions?.message)
        const inFile = importFilter ? found.filter((transaction) => importFilter.lines.includes(transaction.name)) : found
        return toDecideOnly ? inFile.filter((transaction) => gapByBankLine.has(transaction.name)) : inFile

    }, [searchIndex, search, typeFilter, amountFilter.value, unreconciledTransactions?.message, toDecideOnly, gapByBankLine, importFilter]) //// Neoffice — our two filters added

    const setSelectedTransaction = useSetAtom(bankRecSelectedTransactionAtom(bankAccount?.name || ''))

    //// Neoffice — added: coming from a file, its first line is open on the right (once per file)
    const openedFor = useRef<object | null>(null)
    useEffect(() => {
        if (importFilter && openedFor.current !== importFilter && results.length > 0) {
            openedFor.current = importFilter
            setSelectedTransaction([results[0]])
        }
    }, [importFilter, results, setSelectedTransaction])

    const onFilterChange = () => {
        setSelectedTransaction([])
    }

    const onSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        setSearch(e.target.value)
        onFilterChange()
    }

    const onTypeFilterChange = (type: string) => {
        setTypeFilter(type)
        onFilterChange()
    }

    const onClearFilters = () => {
        setSearch('')
        if (inputRef.current) {
            inputRef.current.value = ''
        }
        setTypeFilter('All')
        setAmountFilter({ value: 0, stringValue: '' })
        //// Neoffice — and the two filters of ours
        setToDecideOnly(false)
        setImportFilter(null)
        onFilterChange()
    }

    //// Neoffice — our two filters count as filters. `fileDone`: the list is empty because the lines of the file are all dealt with.
    const ownFilters = search !== '' || typeFilter !== 'All' || amountFilter.value !== 0 || toDecideOnly
    const hasFilters = ownFilters || importFilter !== null
    const fileDone = importFilter !== null && results.length === 0 && !ownFilters

    if (isLoading) {
        return <UnreconciledTransactionsLoadingState />
    }

    //// Neoffice — @container: this list is one column of two, narrow long before the window is. On a tablet, or beside an open
    //// menu, the search shrank to nothing and the filters were drawn over it.
    return <div className="@container flex min-h-0 flex-1 flex-col space-y-1">
        {/* //// Neoffice — the search keeps the width of its words, and has its own line on a phone or in a narrow column */}
        <div className="flex flex-wrap py-2 w-full gap-2 shrink-0 max-md:pt-0">

            <InputGroup variant='outline' className="w-auto min-w-40 flex-1 max-md:basis-full @max-[30rem]:basis-full">
                <label className="sr-only">{_("Search transactions")}</label>
                <InputGroupAddon>
                    <Search className="w-4 h-4 text-ink-gray-5" />
                </InputGroupAddon>
                <Input
                    placeholder={_("Search")}
                    // type='search'
                    variant='outline'
                    onChange={onSearchChange}
                    defaultValue={search}
                    ref={inputRef}
                />
                <InputGroupAddon align='inline-end'>
                    <InputGroupText>{results?.length} <span className="@max-[36rem]:sr-only">{_(results?.length === 1 ? "result" : "results")}</span></InputGroupText>{/* //// Neoffice — the number alone in a narrow column: the word left two letters to what one types */}
                </InputGroupAddon>
            </InputGroup>
            {/* //// Neoffice — a width: beside « To decide » the field was cut at « CHF0.0 » */}
            <div className="w-24 shrink-0">
                <label className="sr-only">{_("Filter by amount")}</label>
                <CurrencyInput
                    groupSeparator={groupSeparator}
                    decimalSeparator={decimalSeparator}
                    transformRawValue={readDecimalComma(groupSeparator, decimalSeparator)} //// Neoffice — « 1500,5 » is 1500.50
                    placeholder={`${currencySymbol} 0${decimalSeparator}00`} //// Neoffice — the space every other amount has
                    decimalsLimit={2}
                    value={amountFilter.stringValue}
                    maxLength={12}
                    decimalScale={2}
                    prefix={currencySymbol + " "} //// Neoffice — the space, as above
                    onValueChange={(v, _n, values) => {
                        // If the input ends with a decimal or a decimal with trailing zeroes, store the string since we need the user to be able to type the decimals.
                        // When the user eventually types the decimals or blurs out, the value is formatted anyway.
                        // Otherwise store the float value
                        // Check if the value ends with a decimal or a decimal with trailing zeroes
                        const isDecimal = v?.endsWith(decimalSeparator) || v?.endsWith(decimalSeparator + '0')
                        const newValue = isDecimal ? v : values?.float ?? ''
                        const nextAmountFilter = {
                            value: Number(newValue),
                            stringValue: newValue
                        }
                        const hasAmountFilterChanged = amountFilter.value !== nextAmountFilter.value || amountFilter.stringValue !== nextAmountFilter.stringValue

                        setAmountFilter(nextAmountFilter)

                        // `onValueChange` also fires on blur; avoid clearing selected transaction unless filter value actually changed.
                        if (hasAmountFilterChanged) {
                            onFilterChange()
                        }
                    }}
                    // @ts-expect-error - CurrencyInputProps doesn't have a variant prop but Input does
                    variant={"outline"}
                    customInput={Input}
                />
            </div>
            <div>
                <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                        <Button variant="outline" size='md' className="min-w-32 text-start max-md:min-w-0 @max-[40rem]:min-w-0">{/* //// Neoffice — no wider than its word on a phone or in a narrow column */}
                            {typeFilter === 'All' ? <DollarSign className="text-ink-gray-5" /> : typeFilter === 'Debits' ? <ArrowUpRight className="text-ink-red-3" /> : <ArrowDownRight className="text-ink-green-3" />}
                            {_(typeFilter)}
                            <ChevronDown className="text-ink-gray-5" />
                        </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent>
                        <DropdownMenuItem onClick={() => onTypeFilterChange('All')}><DollarSign /> {_("All")}</DropdownMenuItem>
                        <DropdownMenuItem onClick={() => onTypeFilterChange('Debits')}><ArrowUpRight className="text-ink-red-3" /> {_("Debits")}</DropdownMenuItem>
                        <DropdownMenuItem onClick={() => onTypeFilterChange('Credits')}><ArrowDownRight className="text-ink-green-3" /> {_("Credits")}</DropdownMenuItem>
                    </DropdownMenuContent>
                </DropdownMenu>
            </div>
            {/* //// Neoffice — added: the filter « To decide », shown when a line waits for a decision */}
            {toDecide.length > 0 && (
                <Button
                    variant="outline"
                    size="md"
                    className={cn(toDecideOnly && "border-outline-amber-3 bg-surface-amber-1 text-ink-amber-4 hover:bg-surface-amber-2")}
                    aria-pressed={toDecideOnly}
                    onClick={() => { setToDecideOnly((current) => !current); onFilterChange() }}>
                    {_("To decide")}
                    {/* //// Neoffice — the count is a small disk (neoffice.css) */}
                    <span className="neoffice-count inline-flex h-4.5 min-w-5 items-center justify-center rounded-full px-1.5 text-xs font-semibold">{toDecide.length}</span>
                </Button>
            )}
        </div>

        {/* //// Neoffice — added: the file the lines come from, and the way back to the bank files */}
        {importFilter && (
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 rounded-md border border-outline-amber-2 bg-surface-amber-1 px-3 py-1.5 text-sm text-ink-amber-4">
                <span className="inline-flex items-center gap-2">
                    {_("Lines of the file of {0} that wait", [importFilter.label])}
                    <button type="button" aria-label={_("Clear Filters")} className="rounded-sm p-0.5 hover:bg-surface-amber-2" onClick={() => { setImportFilter(null); onFilterChange() }}>
                        <XIcon className="size-3.5" />
                    </button>
                </span>
                <Button size="sm" variant="outline" onClick={() => { setImportFilter(null); setTab("Bank Files") }}>
                    {_("Back to bank files")}
                </Button>
            </div>
        )}

        {error && <ErrorBanner error={error} />}

        {/* //// Neoffice — not while the list is the lines of one file: the older lines are not the person's business there */}
        {!importFilter && <OlderUnreconciledTransactionsBanner />}

        {results.length === 0 && <NoTransactionsFoundBanner
            onClearFilters={hasFilters ? onClearFilters : undefined}
            //// Neoffice — the lines of the file are all dealt with: that is good news, not an empty search
            text={fileDone ? _("Everything is dealt with") : hasFilters ? _("No transactions found for the given filters.") : _("No unreconciled transactions found")}
            description={fileDone ? undefined : hasFilters ? _("Try adjusting your search or filter criteria.") : _("Import your bank statement to get started.")} />}

        <VirtualizedListBody
            items={results}
            estimateSize={74}
            getItemKey={(transaction) => transaction.name}
        >
            {(transaction) => <UnreconciledTransactionItem transaction={transaction} />}
        </VirtualizedListBody>

    </div>
}

const NoTransactionsFoundBanner = ({ text, description, onClearFilters }: { text: string, description?: string, onClearFilters?: () => void }) => {
    const bankAccount = useAtomValue(selectedBankAccountAtom) //// Neoffice — for the deposit of a statement below

    return <Empty>
        <EmptyMedia>
            <ListIcon />
        </EmptyMedia>
        <EmptyHeader>
            <EmptyTitle>{text}</EmptyTitle>
            {description && <EmptyDescription>{description}</EmptyDescription>}
        </EmptyHeader>
        <EmptyContent>
            {onClearFilters ? <Button type='button' size='sm' variant='subtle' onClick={onClearFilters}>{/* //// Neoffice — written in English outside the dictionary upstream */}{_("Clear Filters")}</Button> :
                //// Neoffice — a statement of a Swiss bank first (camt.053 in XML, or PDF: our import); ERPNext's own importer after it
                <div className="flex flex-wrap items-center justify-center gap-2">
                    <Button type='button' size='sm' variant='subtle' onClick={() => depositStatement(bankAccount?.name)}>
                        {_("Import a bank statement (XML or PDF)")}
                    </Button>
                    <Button type='button' asChild size='sm' variant='ghost'>
                        <Link to="/statement-importer">
                            {_("Import a CSV or Excel file")}
                        </Link>
                    </Button>
                </div>}
        </EmptyContent>
    </Empty>
}

const UnreconciledTransactionsLoadingState = () => {

    return <div className="flex flex-col gap-2 py-2">
        <div className="flex items-center gap-2 pb-2">
            <Skeleton className="h-9.5 w-full" />
            <Skeleton className="h-9.5 min-w-36" />
            <Skeleton className="h-9.5 min-w-32" />
        </div>
        {Array.from({ length: 6 }).map((_, index) => (
            <Skeleton key={index} className="h-16 w-full" />
        ))}
    </div>
}

const UnreconciledTransactionItem = ({ transaction }: { transaction: UnreconciledTransaction }) => {

    const selectedBank = useAtomValue(selectedBankAccountAtom)

    const [selectedTransaction, setSelectedTransaction] = useAtom(bankRecSelectedTransactionAtom(selectedBank?.name || ''))

    const { amount, isWithdrawal } = useIsTransactionWithdrawal(transaction)

    const isSelected = selectedTransaction?.some((t) => t.name === transaction.name)

    const currency = transaction.currency ?? selectedBank?.account_currency ?? getCompanyCurrency(selectedBank?.company ?? '')

    //// Neoffice — added: the gap this line left on its invoice, when it came from an import and nobody has decided yet
    const gap = useLinesToDecide(selectedBank?.name).byBankLine.get(transaction.name)

    const handleSelectTransaction = (event: React.MouseEvent<HTMLDivElement>) => {
        // If the user is pressing the shift key, add/remove the transaction from the selected transactions
        if (event.shiftKey) {
            setSelectedTransaction(isSelected ? selectedTransaction.filter((t) => t.name !== transaction.name) : [...selectedTransaction, transaction])
        } else {
            setSelectedTransaction([transaction])
        }
    }

    return <div className="py-1.5">{/* //// Neoffice — py-1 upstream */}
        <div data-chosen={isSelected || undefined} //// Neoffice — added, with neoffice-bank-line: the look of a line (neoffice.css)
            className={cn("neoffice-bank-line border outline rounded-md p-2 mx-0.5 cursor-pointer transition-[color,box-shadow, bg] hover:bg-surface-gray-1",
            isSelected ? "bg-surface-gray-1 border-outline-gray-5 outline-outline-gray-5" : "border-outline-gray-2 outline-none"
        )}
            role='button'
            tabIndex={0}
            onClick={handleSelectTransaction}>
            <div className="flex justify-between items-start w-full">
                <div className="space-y-1 overflow-hidden whitespace-pre-wrap">
                    {/* //// Neoffice — flex-wrap on a phone: the reference was cut */}
                    <div className="flex items-center gap-1 max-md:flex-wrap">
                        <span className="font-medium text-sm">{formatDate(transaction.date)}</span>
                        {transaction.transaction_type &&
                            <Badge theme="blue">{transaction.transaction_type}</Badge>}
                        {transaction.reference_number && <Badge
                            title={transaction.reference_number}
                            className="block min-w-0 max-w-[300px] shrink overflow-hidden text-ellipsis whitespace-nowrap max-md:max-w-full" //// Neoffice — a long reference ends with an ellipsis in a narrow column: it was cut (a flex box draws none)
                        >
                            {_("Ref")}: {transaction.reference_number}</Badge>}

                        {transaction.matched_transaction_rule && <Badge
                            theme="violet"
                            title={_("Matched by rule")}>
                            <ZapIcon className="w-4 h-4" /> {transaction.matched_transaction_rule}</Badge>}
                    </div>
                    <span className="text-sm wrap-anywhere" title={transaction.description}>{transaction.description}</span>
                    {/* //// Neoffice — added: the gap, amber like the state « To decide » of the bank files. Closed up: the parent keeps every space */}
                    {gap && <div><span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-surface-amber-2 px-2.5 py-0.5 text-xs font-medium text-ink-amber-4"><span className="size-1.5 rounded-full bg-current" />{_("Difference of {0}: {1}", [formatCurrency(Math.abs(gap.gap), currency), kindLabel(gap.kind)])}</span></div>}
                </div>
                <div className="gap-1 flex flex-col items-end min-w-36 h-full text-end max-md:min-w-28">
                    {isWithdrawal ? <ArrowUpRight className="size-5 text-ink-red-3" /> : <ArrowDownRight className="size-5 text-ink-green-3" />}
                    {amount && amount > 0 && <span className="font-semibold font-numeric text-base">{formatCurrency(amount, currency)}</span>}
                    {amount !== transaction.unallocated_amount && <span className="text-xs leading-normal text-ink-gray-5">{formatCurrency(transaction.unallocated_amount, currency)} {_("Unallocated")}</span>}
                </div>
            </div>
        </div>
    </div>
}


const VouchersSection = () => {

    const selectedBank = useAtomValue(selectedBankAccountAtom)
    const selectedTransactions = useAtomValue(bankRecSelectedTransactionAtom(selectedBank?.name || ''))


    if (selectedTransactions.length === 0) {
        return <Empty>
            <EmptyMedia>
                <ReceiptIcon />
            </EmptyMedia>
            <EmptyHeader>
                <EmptyTitle>{_("Select a transaction to match and reconcile with vouchers")}</EmptyTitle>
            </EmptyHeader>
        </Empty>
    }

    if (selectedTransactions.length > 1) {
        return <OptionsForMultipleTransactions transactions={selectedTransactions} />
    }

    return <div className="mt-2 flex min-h-0 flex-1 flex-col">
        <OptionsForSingleTransaction transaction={selectedTransactions[0]} />
    </div>
}

const useKeyboardShortcuts = () => {
    const setTransferModalOpen = useSetAtom(bankRecTransferModalAtom)
    const setRecordPaymentModalOpen = useSetAtom(bankRecRecordPaymentModalAtom)
    const setRecordJournalEntryModalOpen = useSetAtom(bankRecRecordJournalEntryModalAtom)

    useHotkeys('meta+p', () => {
        // 
        setRecordPaymentModalOpen(true)
    }, {
        enabled: true,
        enableOnFormTags: false,
        preventDefault: true
    })

    useHotkeys('meta+b', () => {
        // 
        setRecordJournalEntryModalOpen(true)
    }, {
        enabled: true,
        enableOnFormTags: false,
        preventDefault: true
    })

    useHotkeys('meta+i', () => {
        // 
        setTransferModalOpen(true)
    }, {
        enabled: true,
        enableOnFormTags: false,
        preventDefault: true
    })

    return {
        setTransferModalOpen,
        setRecordPaymentModalOpen,
        setRecordJournalEntryModalOpen
    }
}

const OptionsForMultipleTransactions = ({ transactions }: { transactions: UnreconciledTransaction[] }) => {

    const { setTransferModalOpen, setRecordPaymentModalOpen, setRecordJournalEntryModalOpen } = useKeyboardShortcuts()

    return <div className="flex flex-col py-4">
        <Card className="gap-2">
            <CardHeader>
                <CardTitle>
                    <div className="flex items-center justify-between">
                        <span className="text-md font-medium">{transactions.length} {_(transactions.length === 1 ? _("transaction selected") : _("transactions selected"))}</span>
                        <span className="text-md font-medium font-numeric">
                            {formatCurrency(transactions.reduce((acc, transaction) => acc + (transaction.unallocated_amount ?? 0), 0), transactions[0].currency ?? '')}
                        </span>
                    </div>
                </CardTitle>
            </CardHeader>
            <CardContent>
                <SelectedTransactionsTable />

                <CardAction className="mt-4 justify-self-center">
                    <div className="flex gap-3 justify-center">
                        <TooltipProvider>
                            <div className="flex gap-4 justify-center">
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Button
                                            size='md'
                                            aria-label={_("Record a bank journal entry for expenses, income or split transactions")}
                                            onClick={() => setRecordJournalEntryModalOpen(true)}>
                                            <Landmark /> {_("Bank Entry")}
                                        </Button>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                        {_("Record a journal entry for expenses, income or split transactions")}
                                        <KbdGroup className="ms-2">
                                            <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                            <Kbd>B</Kbd>
                                        </KbdGroup>
                                    </TooltipContent>
                                </Tooltip>
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Button
                                            variant='outline'
                                            size='md'
                                            aria-label={_("Record a payment entry against a customer or supplier")}
                                            onClick={() => setRecordPaymentModalOpen(true)}>
                                            <Receipt /> {_("Record Payment")}
                                        </Button>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                        {_("Record a payment entry against a customer or supplier")}
                                        <KbdGroup className="ms-2">
                                            <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                            <Kbd>P</Kbd>
                                        </KbdGroup>
                                    </TooltipContent>
                                </Tooltip>

                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Button
                                            variant='outline'
                                            size='md'
                                            aria-label={_("Record an internal transfer to another bank/credit card/cash account")}
                                            onClick={() => setTransferModalOpen(true)}>
                                            <ArrowRightLeft /> {_("Transfer")}
                                        </Button>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                        {_("Record an internal transfer to another bank/credit card/cash account")}
                                        <KbdGroup className="ms-2">
                                            <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                            <Kbd>I</Kbd>
                                        </KbdGroup>
                                    </TooltipContent>
                                </Tooltip>

                            </div>
                        </TooltipProvider>
                    </div>
                </CardAction>
            </CardContent>
        </Card>

    </div>
}


const OptionsForSingleTransaction = ({ transaction }: { transaction: UnreconciledTransaction }) => {

    const { setTransferModalOpen, setRecordPaymentModalOpen, setRecordJournalEntryModalOpen } = useKeyboardShortcuts()
    const scroller = useRef<HTMLDivElement>(null) //// Neoffice — the box of the cards and the vouchers (below)

    return <div className="flex min-h-0 flex-1 flex-col gap-3">
        <TooltipProvider>
            {/* //// Neoffice — the three buttons and the filters stay on ONE line whatever the width of the column (Daniel, 11.11): the icons
                go below 40rem, the text is a size smaller below 29rem, and only under 26rem do they wrap rather than being cut. Upstream:
                gap-4 and no wrapping, the third button was cut in a narrow column. */}
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-1.5 @[26rem]:flex-nowrap">
                <div className="flex min-w-0 flex-wrap gap-1.5 @[26rem]:flex-nowrap @max-[29rem]:*:text-sm @max-[40rem]:[&_svg]:hidden">
                    <Tooltip>
                        <TooltipTrigger asChild>
                            <Button
                                variant='outline'
                                size='md'
                                aria-label={_("Record a payment entry against a customer or supplier")}
                                onClick={() => setRecordPaymentModalOpen(true)}>
                                <Receipt /> {_("Record Payment")}
                            </Button>
                        </TooltipTrigger>
                        <TooltipContent>
                            {_("Record a payment entry against a customer or supplier")}
                            <KbdGroup className="ms-2">
                                <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                <Kbd>P</Kbd>
                            </KbdGroup>
                        </TooltipContent>
                    </Tooltip>
                    <Tooltip>
                        <TooltipTrigger asChild>
                            <Button
                                variant='outline'
                                size='md'
                                aria-label={_("Record a bank journal entry for expenses, income or split transactions")}
                                onClick={() => setRecordJournalEntryModalOpen(true)}>
                                <Landmark /> {_("Bank Entry")}
                            </Button>
                        </TooltipTrigger>
                        <TooltipContent>
                            {_("Record a journal entry for expenses, income or split transactions")}
                            <KbdGroup className="ms-2">
                                <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                <Kbd>B</Kbd>
                            </KbdGroup>
                        </TooltipContent>
                    </Tooltip>
                    <Tooltip >
                        <TooltipTrigger asChild>
                            <Button
                                variant='outline'
                                size='md'
                                aria-label={_("Record an internal transfer to another bank/credit card/cash account")}
                                onClick={() => setTransferModalOpen(true)}>
                                <ArrowRightLeft /> {_("Transfer")}
                            </Button>
                        </TooltipTrigger>
                        <TooltipContent>
                            {_("Record an internal transfer to another bank/credit card/cash account")}
                            <KbdGroup className="ms-2">
                                <Kbd><KeyboardMetaKeyIcon /></Kbd>
                                <Kbd>I</Kbd>
                            </KbdGroup>
                        </TooltipContent>
                    </Tooltip>
                </div>
                <MatchFilters />
            </div>
        </TooltipProvider>
        {/* //// Neoffice — one box scrolls under the buttons: the cards of the line (the gap to decide, the invoices it settles), the rule,
            then the vouchers. Upstream: the vouchers alone scroll, and a card above them left them no height. The foot of the gap card
            sticks to the bottom of this box. */}
        <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto">
            <div className="flex flex-col gap-3">
                <GapDecisionCard key={transaction.name} transaction={transaction} />
                <LineInvoicesCard key={`${transaction.name}-invoices`} transaction={transaction} />
                {transaction.matched_transaction_rule && <RuleAction transaction={transaction} />}
                <VouchersForTransaction transaction={transaction} scroller={scroller} />
            </div>
        </div>
    </div>
}

const RuleAction = ({ transaction }: { transaction: UnreconciledTransaction }) => {

    const { data: rule } = useGetRuleForTransaction(transaction)
    const setTransferModalOpen = useSetAtom(bankRecTransferModalAtom)
    const setRecordPaymentModalOpen = useSetAtom(bankRecRecordPaymentModalAtom)
    const setRecordJournalEntryModalOpen = useSetAtom(bankRecRecordJournalEntryModalAtom)

    const getActionIcon = () => {
        if (!rule) return null
        switch (rule.classify_as) {
            case "Bank Entry":
                return <Landmark />
            case "Payment Entry":
                return <Receipt className="w-6 h-6" />
            case "Transfer":
                return <ArrowRightLeft />
            default:
                return <ZapIcon />
        }
    }

    const getActionStyles = () => {
        if (!rule) return {}
        switch (rule.classify_as) {
            case "Bank Entry":
                return {
                    border: "border-outline-blue-3",
                    bg: "bg-surface-blue-1/50",
                    text: "text-ink-blue-4",
                    theme: "blue",
                }
            case "Payment Entry":
                return {
                    border: "border-outline-green-3",
                    bg: "bg-surface-green-1/50",
                    text: "text-ink-green-4",
                    theme: "green",
                }
            case "Transfer":
                return {
                    border: "border-outline-violet-3",
                    bg: "bg-surface-violet-2/50",
                    text: "text-ink-violet-4",
                    theme: "violet",
                }
            default:
                return {
                    border: "border-outline-amber-3",
                    bg: "bg-surface-amber-1/50",
                    text: "text-ink-amber-4",
                    theme: "orange",
                }
        }
    }

    const handleActionClick = () => {
        if (!rule) return
        switch (rule.classify_as) {
            case "Bank Entry":
                setRecordJournalEntryModalOpen(true)
                break
            case "Payment Entry":
                setRecordPaymentModalOpen(true)
                break
            case "Transfer":
                setTransferModalOpen(true)
                break
        }
    }

    const getActionDescription = () => {
        if (!rule) return ""
        switch (rule.classify_as) {
            case "Bank Entry":
                return _("Create a journal entry for expenses, income or split transactions")
            case "Payment Entry":
                return _("Record a payment entry against a customer or supplier")
            case "Transfer":
                return _("Record an internal transfer to another bank/credit card/cash account")
            default:
                return _("Create a new entry based on the rule")
        }
    }

    useHotkeys('alt+r', () => {
        handleActionClick()
    }, {
        enabled: true,
        enableOnFormTags: false,
        preventDefault: true
    })

    const styles = getActionStyles()

    if (!rule) {
        return null
    }

    return (
        <Card className={`border ${styles.border} ${styles.bg} shadow-sm hover:shadow-md transition-all duration-200`}>
            <CardHeader className="pb-0">
                <CardTitle className="flex justify-between items-center gap-3">
                    <div className="flex items-center gap-3">
                        <div className={`px-2.5 rounded-lg ${styles.bg} ${styles.text}`}>
                            {getActionIcon()}
                        </div>
                        <div className="flex flex-col gap-0.5">
                            <span className="font-semibold text-lg">{rule.rule_name}</span>
                            <span className="text-sm text-ink-gray-5 font-normal">
                                {rule.rule_description || _("Rule matched based on transaction description and other criteria.")}
                            </span>
                        </div>
                    </div>
                    <div className="flex items-center gap-0.5">
                        <Badge size='lg'
                            theme={rule.classify_as === "Bank Entry" ? "blue" : rule.classify_as === "Payment Entry" ? "green" : rule.classify_as === "Transfer" ? "violet" : "orange"}>
                            {_(rule.classify_as)}{/* //// Neoffice — a value of a Select, in the language of the person */}
                        </Badge>
                    </div>
                </CardTitle>
            </CardHeader>
            <CardContent className="pt-0 space-y-3">
                <div className="flex items-center justify-between p-2 bg-surface-white rounded-lg border border-outline-gray-1">
                    <div className="flex items-center gap-2">
                        <BadgeCheck className="w-4 h-4 text-ink-green-3" />
                        <span className="text-sm font-medium text-ink-gray-8">{_("Recommended Action")}</span>
                    </div>
                    <Badge variant="ghost" theme={styles.theme as "blue" | "green" | "violet" | "orange"}>
                        {_("Priority")} {rule.priority}
                    </Badge>
                </div>

                <div className="space-y-2">

                    {rule.account && (
                        <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-ink-gray-8">{_("Account")}:</span>
                            <span className="text-sm">{rule.account}</span>
                        </div>
                    )}

                    {rule.party_type && rule.party && (
                        <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-ink-gray-8">{_("Party")}:</span>
                            <span className="text-sm">{rule.party} ({_(rule.party_type)})</span>
                        </div>
                    )}
                </div>

                <div className="pt-1">
                    <Button
                        onClick={handleActionClick}
                        className={`w-full`}
                        theme={styles.theme as "blue" | "green" | "violet"}
                        size="md"
                    >
                        {getActionIcon()}
                        <span>{_("Create")} {_(rule.classify_as)}</span>{/* //// Neoffice — the button read « Créer Bank Entry » */}
                    </Button>
                    <p className="text-sm text-ink-gray-5 mt-2 text-center leading-relaxed">
                        {getActionDescription()}
                    </p>
                </div>
            </CardContent>
        </Card>
    )
}

//// Neoffice — scroller: the box this list scrolls in, with the cards above it (OptionsForSingleTransaction)
const VouchersForTransaction = ({ transaction, scroller }: { transaction: UnreconciledTransaction, scroller: RefObject<HTMLDivElement | null> }) => {

    const { data: vouchers, isLoading, error } = useGetVouchersForTransaction(transaction)

    const voucherList = vouchers?.message ?? []

    if (error) {
        return <ErrorBanner error={error} />
    }

    if (isLoading) {
        //// Neoffice — the id is where the line « N vouchers could match » of the cards takes the person (MatchingVouchersHint)
        return <div id={VOUCHERS_ANCHOR} className="flex flex-col gap-2">
            <div className="flex items-center gap-2 text-sm text-ink-gray-5">
                <Separator className="flex-1" />
                <span>{/* //// Neoffice — written in English outside the dictionary upstream */}{_("or")}</span>
                <Separator className="flex-1" />
            </div>
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
        </div>
    }

    //// Neoffice — the id: see above. No height of its own any more: the list takes the place its rows need in the box that scrolls
    return <div id={VOUCHERS_ANCHOR} className="relative flex flex-col space-y-2">
        <div className="flex shrink-0 items-center gap-2 text-sm text-ink-gray-5">
            <Separator className="flex-1" />
            <span>{/* //// Neoffice — written in English outside the dictionary upstream */}{_("or")}</span>
            <Separator className="flex-1" />
        </div>
        {voucherList.length === 0 && <Empty className="my-4">
            <EmptyMedia>
                <ReceiptIcon />
            </EmptyMedia>
            <EmptyHeader>

                <EmptyTitle>{_("No vouchers found for this transaction")}</EmptyTitle>
            </EmptyHeader>
        </Empty>}
        {/* //// Neoffice — VirtualizedListBody upstream, which scrolls by itself */}
        <VirtualizedListInScroller
            items={voucherList}
            estimateSize={121}
            getItemKey={(voucher) => voucher.name}
            scroller={scroller} //// Neoffice — the column that scrolls
        >
            {(voucher, index) => <VoucherItem voucher={voucher} index={index} />}
        </VirtualizedListInScroller>{/* //// Neoffice — closes ours */}
    </div >
}

const VoucherItem = ({ voucher, index }: { voucher: LinkedPayment, index: number }) => {

    const selectedBank = useAtomValue(selectedBankAccountAtom)
    const selectedTransaction = useAtomValue(bankRecSelectedTransactionAtom(selectedBank?.name || ''))

    //// Neoffice — added: a draft Journal Entry is reconciled in the bank entry window, opened on it
    const setDraftCompletion = useSetAtom(bankRecDraftCompletionAtom)
    const setRecordEntryOpen = useSetAtom(bankRecRecordJournalEntryModalAtom)

    const { amountMatches, postingDateMatches, referenceDateMatches, referenceMatchesFull, referenceMatchesPartial, isSuggested } = useMemo(() => {

        const transaction = selectedTransaction?.[0]

        // We need to check if the following details match:
        // Amount
        // Date
        // Reference/Description: Full or partial
        // Whether this is suggested or not - depends on the above scores

        const precision = getCurrencyPrecision(voucher.currency)
        const amountMatches = transaction?.unallocated_amount != null &&
            flt(voucher.paid_amount, precision) === flt(transaction.unallocated_amount, precision)
        const postingDateMatches = voucher.posting_date === transaction?.date
        const referenceDateMatches = voucher.reference_date === transaction?.date
        //// Neoffice — guarded, twice: a voucher without a reference matched every line without one, and `includes(undefined)` below
        //// lit « Partial Match » (and the suggestion) on the wrong rows
        const referenceMatchesFull = !!voucher.reference_no && (voucher.reference_no === transaction?.reference_number || voucher.reference_no === transaction?.description)

        const referenceMatchesPartial = !!voucher.reference_no && (transaction?.reference_number?.includes(voucher.reference_no) || transaction?.description?.includes(voucher.reference_no))


        const isSuggested = amountMatches && (postingDateMatches || referenceDateMatches || referenceMatchesPartial) && index === 0

        return { isSelected: false, amountMatches, postingDateMatches, referenceDateMatches, referenceMatchesFull, referenceMatchesPartial, isSuggested: isSuggested }

    }, [voucher, selectedTransaction, index])

    const { reconcileTransaction, loading } = useReconcileTransaction()
    //// Neoffice — added: what the server says of the difference, once it said there is one (see onClick)
    const [question, setQuestion] = useState<VoucherDifference | null>(null)
    const { call: askDifference, loading: checking } = useVoucherDifference()

    const onClick = () => {
        if (!selectedTransaction) {
            return
        }
        //// Neoffice — added: ERPNext reconciles a clicked voucher straight away; a DRAFT Journal Entry cannot be, so the bank entry
        //// window opens on it (dates, difference with the bank line, rows). Only our get_linked_payments returns drafts.
        if (voucher.is_draft === 1 && voucher.doctype === 'Journal Entry' && selectedTransaction.length === 1) {
            setDraftCompletion(voucher.name)
            setRecordEntryOpen(true)
            return
        }
        //// Neoffice — added: a voucher that says MORE than the line is not matched at the click. The person says what becomes of the
        //// difference first (the server refuses it otherwise). A smaller one goes through as upstream: one transfer may pay several.
        //// The server says whether there is a difference: this list gives a payment in the currency of the company, the line is in
        //// the one of the account.
        const transaction = selectedTransaction[0]
        if (amountMatches) {
            reconcileTransaction(transaction, voucher)
            return
        }
        askDifference(transaction, voucher).then((said) => {
            if (!said) return
            if (said.difference > 0) setQuestion(said)
            else reconcileTransaction(transaction, voucher)
        })
    }

    return <div className="py-1 px-1">
        {/* //// Neoffice — added: see onClick */}
        {question && selectedTransaction?.[0] && (
            <VoucherDifferenceModal
                transaction={selectedTransaction[0]}
                voucher={voucher}
                first={question}
                loading={loading}
                onClose={() => setQuestion(null)}
                onAnswer={(answer) => reconcileTransaction(selectedTransaction[0], voucher, answer, () => setQuestion(null))}
            />
        )}
        <div
            data-suggested={isSuggested || undefined} //// Neoffice — added, with neoffice-voucher: the look of a document (neoffice.css)
            className={cn("neoffice-voucher border outline overflow-hidden relative rounded-md p-2",
                isSuggested ? "border-outline-green-4 bg-surface-green-1/40 outline-outline-green-4" : "border-outline-gray-2 outline-transparent"
            )}
        >

            {/* //// Neoffice — max-md: the button under the document, over the whole width: it left the card on a phone */}
            <div className="flex justify-between items-end gap-2 max-md:flex-col max-md:items-stretch">
                <div className="flex flex-col gap-2">
                    <div className={cn("flex items-center gap-2 max-md:flex-wrap", isSuggested && "max-md:pe-20")}>
                        <Badge size='md'>{_(voucher.doctype)}</Badge>
                        {/* //// Neoffice — added: the rows that are draft Journal Entries */}
                        {voucher.is_draft === 1 && <Badge size='md' variant='outline' theme='orange'><FileEditIcon />{_("Draft")}</Badge>}
                        <a target="_blank"
                            href={`/desk/${slug(voucher.doctype)}/${voucher.name}`}
                            className="underline underline-offset-2 text-base max-md:whitespace-nowrap" //// Neoffice — max-md: a phone
                        >{voucher.name}</a>
                    </div>
                    {voucher.party && voucher.party_type && <div className="flex items-center gap-1.5 text-base">
                        <User size='18px' />
                        <span>{_(voucher.party_type)}</span>
                        <a target="_blank"
                            href={`/desk/${slug(voucher.party_type)}/${voucher.party}`}
                            className="underline underline-offset-2"
                        >{voucher.party}</a>
                    </div>}
                    <TooltipProvider>
                        <div className="neoffice-voucher-facts flex items-start gap-8 py-0.5 max-md:flex-wrap max-md:gap-x-4 max-md:gap-y-1.5">{/* //// Neoffice — on two lines on a phone; the class: the amount, then the dates (neoffice.css) */}
                            <div className="flex flex-col gap-1 min-w-24">
                                <div className="text-xs text-ink-gray-6">{_("Amount")}</div>
                                <div className="text-base font-medium flex items-center gap-1">{formatCurrency(voucher.paid_amount, voucher.currency)} {amountMatches ? <MatchBadge matchType="full" label={_("Amount matches the selected transaction")} /> : <MatchBadge matchType="none" label={_("Amount does not match the selected transaction")} />}</div>
                            </div>

                            <div className="flex flex-col gap-1 min-w-24">
                                <div className="text-xs text-ink-gray-6">{_("Posted On")}</div>
                                <div className="text-base font-medium flex items-center gap-1">{formatDate(voucher.posting_date)} {postingDateMatches ? <MatchBadge matchType="full" label={_("Posting date matches the selected transaction")} /> : <MatchBadge matchType="none" label={_("Posting date does not match the selected transaction")} />}</div>
                            </div>

                            {voucher.reference_date && <div className="flex flex-col gap-1 min-w-24">
                                <div className="text-xs text-ink-gray-6">{_("Reference Date")}</div>
                                <div className="text-base font-medium flex items-center gap-1">{formatDate(voucher.reference_date)} {referenceDateMatches ? <MatchBadge matchType="full" label={_("Reference date matches the selected transaction")} /> : <MatchBadge matchType="none" label={_("Reference date does not match the selected transaction")} />}</div>
                            </div>}

                        </div>
                        {voucher.reference_no && <div className="flex items-start gap-1">
                            <span className="text-p-base">
                                {voucher.reference_no}
                                &nbsp;&nbsp;
                                <Tooltip>
                                    <TooltipTrigger>
                                        <Badge theme={referenceMatchesFull ? "green" : referenceMatchesPartial ? "orange" : "red"} variant={referenceMatchesFull || referenceMatchesPartial ? "subtle" : "outline"}>
                                            {referenceMatchesFull ? `${_("Complete Match")}` : referenceMatchesPartial ? `${_("Partial Match")}` : `${_("No Match")}`}</Badge>
                                    </TooltipTrigger>
                                    <TooltipContent side="top">
                                        {referenceMatchesFull ? `${_("Reference matches the selected transaction")}` : referenceMatchesPartial ? `${_("Reference matches the selected transaction partially")}` : `${_("Reference does not match the selected transaction")}`}
                                    </TooltipContent>
                                </Tooltip>
                            </span>
                        </div>}
                    </TooltipProvider>
                </div>
                <div>
                    <Button
                        className="max-md:w-full" //// Neoffice — max-md: a phone
                        variant={isSuggested || amountMatches ? "solid" : "outline"}
                        theme={isSuggested || amountMatches ? "green" : "gray"}
                        onClick={onClick} disabled={loading || checking /* //// Neoffice — checking added */}>{loading ? <><Loader2 className="w-4 h-4 animate-spin" /> {_("Reconciling")}...</> : `${_("Reconcile")}`}</Button>
                </div>
            </div>

            {isSuggested && <div className="absolute top-1.5 end-2 flex items-center gap-1 justify-center">
                <Badge theme="green" variant="subtle" size='md'>{_("Suggested")}</Badge>
            </div>}

        </div>
    </div>
}


const MatchBadge = ({ matchType, label }: { matchType: 'full' | 'partial' | 'none', label: string }) => {
    return <Tooltip>
        <TooltipTrigger>
            {matchType === 'full' ? <BadgeCheck className="text-ink-white fill-surface-green-5 size-4" /> : matchType === 'partial' ?
                <Badge theme="orange" variant="subtle">{_("Partial Match")}</Badge> :
                <XCircle className="text-ink-red-4 size-4" />}
        </TooltipTrigger>
        <TooltipContent>
            {label}
        </TooltipContent>
    </Tooltip>
}

const OlderUnreconciledTransactionsBanner = () => {

    // A banner to show when there are unreconciled transactions for the given bank account before the current selected date
    const [dates, setDates] = useAtom(bankRecDateAtom)
    const selectedBank = useAtomValue(selectedBankAccountAtom)

    const { data } = useFrappeGetCall<{
        message: {
            count: number,
            oldest_date: string
        }
    }>("erpnext.accounts.doctype.bank_reconciliation_tool.bank_reconciliation_tool.get_older_unreconciled_transactions", {
        bank_account: selectedBank?.name,
        from_date: dates.fromDate,
    }, undefined, {
        revalidateOnFocus: false,
    })

    if (data && data.message.count > 0) {

        return <Alert theme='gray' variant='subtle' className="neoffice-warning">{/* //// Neoffice — the class: the look of a warning (neoffice.css) */}
            <AlertCircleIcon />
            {/* //// Neoffice — flex-wrap: the button goes under the text where both do not fit, it was drawn out of the box */}
            <div className="flex flex-wrap justify-between items-center gap-x-1.5 gap-y-2">
                <div className="min-w-52 flex-1">
                    <AlertTitle> {data.message.count > 1 ? (
                        <span>{_("There are {0} unreconciled transactions before {1}.", [data.message.count.toString(), formatDate(dates.fromDate)])}</span>
                    ) : (
                        <span>{_("There is one unreconciled transaction before {0}.", [formatDate(dates.fromDate)])}</span>
                    )}</AlertTitle>
                    <AlertDescription className="flex justify-between text-balance">
                        {_("The opening balance might not match your bank statement. Would you like to reconcile them?")}
                    </AlertDescription>
                </div>
                <div className="max-w-full">{/* //// Neoffice — see above */}
                    <Button
                        size='sm'
                        type='button'
                        theme='gray'
                        variant='outline'
                        className="h-auto min-h-7 max-w-full shrink whitespace-normal text-start" //// Neoffice — a phone
                        onClick={() => setDates({ fromDate: data.message.oldest_date, toDate: dates.toDate })}>
                        <span>{data.message.count > 1 ? _("View older transactions") : _("View older transaction")}</span>
                        <ArrowRightIcon />
                    </Button>
                </div>
            </div>
        </Alert>
    }

    return null

}

export default MatchAndReconcile