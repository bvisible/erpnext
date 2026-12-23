import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import _ from '@/lib/translate'
import { SettingsIcon } from 'lucide-react' //// Neoffice — the gear our clients know (upstream: FilterIcon)
//// Neoffice — added: the switch for the draft Journal Entries (useAtomValue, bankRecIncludeDraftJE)
import { bankRecIncludeDraftJE, bankRecMatchFilters } from './bankRecAtoms'
import { useAtom, useAtomValue } from 'jotai'
import { Switch } from '@/components/ui/switch'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { useFrappeGetCall } from 'frappe-react-sdk'
import { scrub } from '@/lib/frappe'
import { Fragment, useMemo } from 'react' //// Neoffice — Fragment: the switch below a row

const MatchFilters = () => {
    return (
        <Popover>
            <Tooltip>
                <PopoverTrigger asChild>
                    <TooltipTrigger asChild>
                        <Button size='md' isIconButton variant='outline' aria-label={_("Configure match filters for vouchers")}>
                            <SettingsIcon />{/* //// Neoffice — see the import */}
                        </Button>
                    </TooltipTrigger>
                </PopoverTrigger>
                <TooltipContent>
                    {_("Configure match filters for vouchers")}
                </TooltipContent>
            </Tooltip>
            <PopoverContent>
                <div className="flex flex-col gap-4">
                    <ToggleSwitch label={_("Show Only Exact Amount")} id="exact_match" />
                    <Separator />
                    <MatchFiltersContent />
                    <ToggleSwitch label={_("Bank Transaction")} id="bank_transaction" />
                </div>
            </PopoverContent>
        </Popover>
    )
}

const MatchFiltersContent = () => {

    const { data } = useFrappeGetCall<{ message: string[] }>("erpnext.accounts.doctype.bank_transaction.bank_transaction.get_doctypes_for_bank_reconciliation", undefined,
        "bank_rec_doctypes", {
        revalidateOnFocus: false,
        revalidateIfStale: false,
        revalidateOnReconnect: false,
    }
    )

    const doctypes = useMemo(() => {
        const STANDARD_DOCTYPES = ["Payment Entry", "Journal Entry", "Purchase Invoice", "Sales Invoice"]
        if (data) {
            return data.message.map(doctype => ({
                label: doctype,
                id: scrub(doctype),
            }))

        } else {
            return STANDARD_DOCTYPES.map(doctype => ({
                label: doctype,
                id: scrub(doctype),
            }))
        }
    }, [data])

    //// Neoffice — the drafts only make sense when Journal Entry is among the document types
    const showDraftOption = useAtomValue(bankRecMatchFilters).includes('journal_entry')

    return (
        <div className="flex flex-col gap-4">
            {doctypes.map((doctype) => (
                //// Neoffice — the type of document in the language of the person (its raw name upstream), and Include Drafts under Journal Entry
                <Fragment key={doctype.id}>
                    <ToggleSwitch label={_(doctype.label)} id={doctype.id} />
                    {doctype.id === 'journal_entry' && showDraftOption && <IncludeDraftToggle />}
                </Fragment>
            ))}
        </div>
    )
}

const ToggleSwitch = ({ label, id }: { label: string, id: string }) => {

    const [matchFilters, setMatchFilters] = useAtom(bankRecMatchFilters)

    return <div className="flex items-center space-x-2">
        <Switch id={id} checked={matchFilters.includes(id)} onCheckedChange={(checked) => {
            if (checked) {
                setMatchFilters([...matchFilters, id])
            } else {
                setMatchFilters(matchFilters.filter(filter => filter !== id))
            }
        }} />
        <Label htmlFor={id}>{label}</Label>
    </div>
}

//// Neoffice — added: drives bankRecIncludeDraftJE, which utils.ts passes to our get_linked_payments
const IncludeDraftToggle = () => {

    const [includeDraft, setIncludeDraft] = useAtom(bankRecIncludeDraftJE)

    return <div className="flex items-center space-x-2 ps-4">
        <Switch id="include_draft_je" checked={includeDraft} onCheckedChange={setIncludeDraft} />
        <Label htmlFor="include_draft_je" className="text-ink-gray-5">{_("Include Drafts")}</Label>
    </div>
}

export default MatchFilters