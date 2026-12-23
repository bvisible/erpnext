//// Neoffice — added file (no upstream equivalent). What the page says while no bank is chosen. ERPNext's row of cards said that a company
//// has no bank account; the selector that replaces it is one line, so without this the page under it was blank.
import { LandmarkIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { useCurrentCompany } from "@/hooks/useCurrentCompany"
import _ from "@/lib/translate"
import { useGetBankAccounts } from "./utils"

const NoBankSelected = () => {
    const company = useCurrentCompany()
    const { banks, isLoading, error } = useGetBankAccounts()

    if (isLoading || error) return null

    return <Empty className="h-64 flex-none bg-surface-gray-1">
        <EmptyMedia>
            <LandmarkIcon />
        </EmptyMedia>
        <EmptyHeader>
            <EmptyTitle>{banks.length ? _("Select a bank account to reconcile") : _("No bank accounts found")}</EmptyTitle>
            {!banks.length && <EmptyDescription>{_("You have not added any bank accounts to your company.")}</EmptyDescription>}
        </EmptyHeader>
        {!banks.length && <EmptyContent>
            <Button asChild>
                <a href={`/desk/bank-account?company=${encodeURIComponent(company)}&is_company_account=1`} target="_top">
                    {_("Configure Bank Accounts")}
                </a>
            </Button>
        </EmptyContent>}
    </Empty>
}

export default NoBankSelected
