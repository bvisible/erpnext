//// Neoffice — added file (no upstream equivalent). « Reconciliation » (between entries), next to the bank
//// reconciliation of the statement: pick customers or suppliers, then one party, then tick what settles what.
import { useFrappeGetCall } from "frappe-react-sdk"
import { ChevronLeft } from "lucide-react"
import { useCallback, useEffect, useState } from "react"
import CompanySelector from "@/components/features/BankReconciliation/CompanySelector"
import PartyDetail from "@/components/features/PartyReconciliation/PartyDetail"
import PartyList from "@/components/features/PartyReconciliation/PartyList"
import type { PartyType } from "@/components/features/PartyReconciliation/types"
import { Button } from "@/components/ui/button"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { TooltipProvider } from "@/components/ui/tooltip"
import { H1 } from "@/components/ui/typography"
import { useBackButton } from "@/hooks/useBackButton"
import { useCurrentCompany } from "@/hooks/useCurrentCompany"
import { useIsMobile } from "@/hooks/use-mobile"
import { EMBEDDED } from "@/lib/embedded"
//// Neoffice — added: the icon that takes the page to the whole surface of the screen, and back.
import FullPageButton from "@/components/features/BankReconciliation/FullPageButton"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"

const PartyReconciliation = () => {
    const company = useCurrentCompany() as string
    const [partyType, setPartyType] = useState<PartyType>("Customer")
    const [party, setParty] = useState<string | null>(null)
    // Raised after a reconciliation: the list and the party are asked again.
    const [version, setVersion] = useState(0)

    const { data: currencyData } = useFrappeGetCall<{ message: { default_currency: string } }>(
        "frappe.client.get_value",
        { doctype: "Company", filters: company, fieldname: "default_currency" },
        company ? ["party-reconciliation", "currency", company] : null,
        { revalidateOnFocus: false },
    )
    const currency = currencyData?.message?.default_currency ?? ""

    // Another kind of party or another company: the party chosen belongs to the one before.
    useEffect(() => setParty(null), [partyType, company])

    const isPhone = useIsMobile()
    const toList = useCallback(() => setParty(null), [])
    const back = useBackButton(isPhone && !!party, toList)

    return (
        <TooltipProvider>
            <div className="neoffice-page @container p-4 flex flex-col gap-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                    {!EMBEDDED && <H1 className="neoffice-page-title text-sm font-medium">{_("Reconciliation")}</H1>}
                    <Tabs value={partyType} onValueChange={(value) => setPartyType(value as PartyType)}>
                        <TabsList variant="subtle">
                            <TabsTrigger value="Customer">{_("Customers")}</TabsTrigger>
                            <TabsTrigger value="Supplier">{_("Suppliers")}</TabsTrigger>
                        </TabsList>
                    </Tabs>
                    <div className="flex items-center gap-2">
                        <CompanySelector />
                        {/* //// Neoffice — added: the whole page, and back (FullPageButton), in the corner (Daniel, 11.11). */}
                        <FullPageButton />
                    </div>
                </div>

                <div className="grid gap-4 @3xl:grid-cols-[15rem_minmax(0,1fr)]">
                    {/* The list keeps its place while the party scrolls, and has its scrollbar when it is long. */}
                    <div className={cn("min-w-0 @3xl:sticky @3xl:top-2 @3xl:self-start @3xl:max-h-[calc(100vh-1rem)] @3xl:overflow-y-auto", party && "max-md:hidden")}>
                        <PartyList company={company} partyType={partyType} selected={party} onSelect={setParty} version={version} currency={currency} />
                    </div>
                    {/* On a phone the party takes the place of the list, and this line gives the list back. */}
                    {party && <Button type="button" variant="ghost" size="md" className="-ms-2.5 justify-self-start md:hidden" onClick={back}><ChevronLeft className="rtl:rotate-180" />{_("Back")}</Button>}
                    {party ? (
                        <PartyDetail company={company} partyType={partyType} party={party} version={version} onReconciled={() => setVersion((current) => current + 1)} />
                    ) : (
                        <div className="flex items-center justify-center rounded-lg border p-12 text-ink-gray-5 text-center">
                            {partyType === "Customer" ? _("Choose a customer to reconcile its payments and credit notes with its invoices.") : _("Choose a supplier to reconcile its payments and debit notes with its invoices.")}
                        </div>
                    )}
                </div>
            </div>
        </TooltipProvider>
    )
}

export default PartyReconciliation
