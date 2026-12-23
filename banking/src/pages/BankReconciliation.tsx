//// Neoffice — the head of the page is ours: the bank in one selector, the figures on one line under it (upstream: BankPicker, a row of
//// cards, and BankAccountBalancePanel, six rows beside them). What matters is the list below (Daniel, 11.11).
import BankSelect from "@/components/features/BankReconciliation/BankSelect"
import NoBankSelected from "@/components/features/BankReconciliation/NoBankSelected"
import BalanceStrip from "@/components/features/BankReconciliation/BalanceStrip"
import FavoriteStar from "@/components/features/BankReconciliation/FavoriteStar"
import FullPageButton, { FULL_PAGE_TAB_PARAM } from "@/components/features/BankReconciliation/FullPageButton"
import ReportsMenu from "@/components/features/BankReconciliation/ReportsMenu"
import BankRecDateFilter from "@/components/features/BankReconciliation/BankRecDateFilter"
import BankTransactionUnreconcileModal from "@/components/features/BankReconciliation/BankTransactionUnreconcileModal"
import CompanySelector from "@/components/features/BankReconciliation/CompanySelector"
import MatchAndReconcile from "@/components/features/BankReconciliation/MatchAndReconcile"
import Settings from "@/components/features/Settings/Settings"
import ActionLog from "@/components/features/ActionLog/ActionLog"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { TooltipProvider } from "@/components/ui/tooltip"
import _ from "@/lib/translate"
//// Neoffice — useEffect: the tab the page is asked to open on. The icons of the reports and the breadcrumb are gone with them (below)
import { lazy, Suspense, useEffect } from "react"
import { FileInputIcon, LandmarkIcon, ListIcon, Loader2Icon, ShuffleIcon } from "lucide-react"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Button } from "@/components/ui/button"
import { useAtom, useAtomValue } from "jotai" //// Neoffice — the tab is an atom
import { bankRecTabAtom, selectedBankAccountAtom } from "@/components/features/BankReconciliation/bankRecAtoms" //// Neoffice — idem
//// Neoffice — added: framed in a tab of the desk, the tab already says where the person is
import { EMBEDDED } from "@/lib/embedded"

const BankReconciliationStatement = lazy(() => import('@/components/features/BankReconciliation/BankReconciliationStatement'))
const BankTransactions = lazy(() => import('@/components/features/BankReconciliation/BankTransactionList'))
const BankClearanceSummary = lazy(() => import('@/components/features/BankReconciliation/BankClearanceSummary'))
const IncorrectlyClearedEntries = lazy(() => import('@/components/features/BankReconciliation/IncorrectlyClearedEntries'))
//// Neoffice — added: every bank file that came in, and what became of each of its lines
const StatementImportsPanel = lazy(() => import('@/components/features/StatementImports/StatementImportsPanel'))

//// Neoffice — added: the tabs of this page, which its address may name (/banking?tab=…, from the « whole page » icon)
const TABS = ["Match and Reconcile", "Bank Files", "Bank Transactions", "Bank Reconciliation Statement", "Bank Clearance Summary", "Incorrectly Cleared Entries"]

//// Neoffice — initialTab: /banking/statement-imports opens on the bank files. The tab is an atom, so that a card of the bank files can
//// take the person to the reconciliation tab.
const BankReconciliation = ({ initialTab }: { initialTab?: string }) => {

    const [, setTab] = useAtom(bankRecTabAtom)
    useEffect(() => {
        const asked = new URLSearchParams(window.location.search).get(FULL_PAGE_TAB_PARAM)
        const wanted = initialTab ?? (asked && TABS.includes(asked) ? asked : null)
        if (wanted) setTab(wanted)
    }, [initialTab, setTab])

    return (
        <div>
            {/* The page owns the viewport height and the tabs/lists below fill what's left, so
                the virtualizers size themselves from layout instead of a measured pixel value. */}
            <div className="px-2 pt-1 flex-col gap-4 md:flex hidden h-dvh">
                {/* //// Neoffice — the head: the bank at the left of the tools, the figures under it. No breadcrumb and no title: the page is named
                    by the tab of the desk or by the menu (Daniel, 11.11: « dans la vue agrandie, enlève le titre »). The rules are in the
                    settings of ERPNext's screen, so they have no button of their own any more. */}
                <div className="flex shrink-0 flex-col gap-3 pt-1">
                    <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
                        <BankSelect />
                        <div className="ms-auto flex flex-wrap items-center justify-end gap-2">
                            {!EMBEDDED && <FavoriteStar />}
                            <TooltipProvider>
                                <Settings />
                                <ActionLog />
                            </TooltipProvider>
                            <CompanySelector />{/* //// Neoffice — no divider */}
                            <BankRecDateFilter />
                            <FullPageButton />{/* //// Neoffice — added */}
                        </div>
                    </div>
                    <BalanceStrip />{/* //// Neoffice — added */}
                </div>
                <BankRecWorkspace />
                <BankTransactionUnreconcileModal />
            </div>
            <div className="md:hidden flex h-screen items-center justify-between">
                <Empty>
                    <EmptyMedia>
                        <LandmarkIcon />
                    </EmptyMedia>
                    <EmptyHeader>
                        <EmptyTitle>
                            {_("Banking")}
                        </EmptyTitle>
                        <EmptyDescription>
                            {_("This screen is not supported on mobile devices.")}
                        </EmptyDescription>
                    </EmptyHeader>
                    <EmptyContent>
                        <Button asChild>
                            <a href="/desk">
                                {_("Go to Desktop")}
                            </a>
                        </Button>
                    </EmptyContent>
                </Empty>

            </div>
        </div>
    )
}

const BankRecWorkspace = () => {
    const selectedBankAccount = useAtomValue(selectedBankAccountAtom)

    //// Neoffice — the tab is an atom (see above). One strip of tabs: the bank files are ours, and the three reports, read from time to time,
    //// are behind one menu, so that the strip fits beside our menu (upstream: five tabs, over the picker and beside the balances).
    const [tab, setTab] = useAtom(bankRecTabAtom)

    return <Tabs value={tab} onValueChange={setTab} className="min-h-0 flex-1 gap-3">
        {/* //// Neoffice — added: the page says what is missing instead of staying blank */}
        {!selectedBankAccount && <NoBankSelected />}
        {selectedBankAccount && <TabsList className="shrink-0">
            <TabsTrigger value="Match and Reconcile"><ShuffleIcon /> {_("Match and Reconcile")}</TabsTrigger>
            <TabsTrigger value="Bank Files"><FileInputIcon /> {_("Bank Files")}</TabsTrigger>
            <TabsTrigger value="Bank Transactions"><ListIcon />{_("Transactions")}</TabsTrigger>
            <ReportsMenu
                reports={[
                    { value: "Bank Reconciliation Statement", label: _("Reconciliation Statement") },
                    { value: "Bank Clearance Summary", label: _("Clearance Summary") },
                    { value: "Incorrectly Cleared Entries", label: _("Incorrectly Cleared") },
                ]}
                value={tab}
                onSelect={setTab}
            />
        </TabsList>}

        {selectedBankAccount && <>
            <TabsContent value="Match and Reconcile" className="flex min-h-0 flex-col">
                <MatchAndReconcile />
            </TabsContent>
            <Suspense fallback={
                <div className="flex items-center justify-center p-16">
                    <Loader2Icon className="size-6 animate-spin text-muted-foreground" />
                </div>
            }>
                {/* //// Neoffice — added */}
                <TabsContent value="Bank Files" className="min-h-0 overflow-y-auto">
                    <StatementImportsPanel />
                </TabsContent>
                <TabsContent value="Bank Reconciliation Statement" className="flex min-h-0 flex-col">
                    <BankReconciliationStatement />
                </TabsContent>
                <TabsContent value="Bank Transactions" className="flex min-h-0 flex-col">
                    <BankTransactions />
                </TabsContent>
                <TabsContent value="Bank Clearance Summary" className="flex min-h-0 flex-col">
                    <BankClearanceSummary />
                </TabsContent>
                <TabsContent value="Incorrectly Cleared Entries" className="flex min-h-0 flex-col">
                    <IncorrectlyClearedEntries />
                </TabsContent>
            </Suspense>
        </>}
    </Tabs>
}

export default BankReconciliation