//// Neoffice — added file (no upstream equivalent). The reports of the reconciliation page (the statement, the clearance summary, the
//// entries cleared incorrectly) behind ONE tab: six tabs did not fit on a line, and these three are read from time to time, not
//// worked in. The tab shows the name of the report that is open, so that the person knows where she is.
import { ChevronDown, ScrollTextIcon } from "lucide-react"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import _ from "@/lib/translate"

export type Report = { value: string; label: string }

// the look of an underlined tab of components/ui/tabs.tsx, for a trigger that opens a menu instead of choosing a tab
const LOOK =
    "relative bottom-px flex items-center justify-center gap-2 whitespace-nowrap border-b border-b-transparent px-0 py-[7px] text-base font-medium text-ink-gray-5 transition-all hover:text-ink-gray-8 focus-visible:shadow-focus-gray focus-visible:outline-none data-[state=active]:border-b-ink-gray-8 data-[state=active]:text-ink-gray-8 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4.5"

const ReportsMenu = ({ reports, value, onSelect }: { reports: Report[]; value: string; onSelect: (value: string) => void }) => {
    const open = reports.find((report) => report.value === value)

    return (
        <DropdownMenu>
            <DropdownMenuTrigger asChild>
                <button type="button" role="tab" aria-selected={!!open} data-state={open ? "active" : "inactive"} className={LOOK}>
                    <ScrollTextIcon />
                    {open ? open.label : _("Reports")}
                    <ChevronDown className="size-4" />
                </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
                {reports.map((report) => (
                    <DropdownMenuItem key={report.value} onSelect={() => onSelect(report.value)}>
                        {report.label}
                    </DropdownMenuItem>
                ))}
            </DropdownMenuContent>
        </DropdownMenu>
    )
}

export default ReportsMenu
