//// Neoffice — added file (no upstream equivalent). The VAT of the charges and deductions of a payment. A discount or a loss on a
//// customer carries VAT: the amount typed is gross, our server cuts it into the charge and its VAT as the rule of the account
//// says, and the table shows the VAT as a row of its own, that is read and never typed. ERPNext books the amount as it is typed.
import { useCallback, useRef, useState } from "react"
import { UseFieldArrayReplace, useFormContext } from "react-hook-form"
import { useFrappePostCall } from "frappe-react-sdk"
import { XIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { TableCell, TableRow } from "@/components/ui/table"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { formatCurrency, flt } from "@/lib/numbers"
import { neofficeApi } from "@/lib/neofficeApi"
import _ from "@/lib/translate"
import { PaymentEntry } from "@/types/Accounts/PaymentEntry"
import { PaymentEntryDeduction } from "@/types/Accounts/PaymentEntryDeduction"

type Rows = PaymentEntryDeduction[]

/** The row of the VAT that was cut out of the row at `index`: always the next one. */
const vatRowOf = (rows: Rows, index: number) => rows[index]?._is_base_for_vat && rows[index + 1]?._is_vat_line ? rows[index + 1] : undefined

export const useDeductionVat = (replace: UseFieldArrayReplace<PaymentEntry, "deductions">, onChanged: VoidFunction) => {

	const { getValues } = useFormContext<PaymentEntry>()
	const { call } = useFrappePostCall<{ message: { deductions: Rows, has_vat: boolean } }>(neofficeApi("bank_reconciliation.calculate_deductions_with_vat"))
	const [isCalculating, setIsCalculating] = useState(false)
	/** the amount the field held when it was entered: leaving it unchanged must not cut the VAT of an amount already net. The
	 *  field says « changed » when it only formats the number again, so its change says nothing. */
	const entered = useRef<number | null>(null)

	const cut = useCallback(async (index: number, gross: number) => {
		const rows = getValues("deductions") ?? []
		const row = rows[index]
		const after = rows.slice(vatRowOf(rows, index) ? index + 2 : index + 1)
		const whole = { ...row, amount: gross, _is_base_for_vat: false }

		setIsCalculating(true)
		try {
			const { message } = await call({ deductions: [whole], company: getValues("company"), is_vat_excluded: false, disable_vat_calculation: false })
			const parts = message.has_vat ? message.deductions.map(part => ({ ...part, amount: flt(part.amount, 2) })) : [whole]
			replace([...rows.slice(0, index), ...parts, ...after])
			onChanged()
		} catch (error) {
			console.error("The VAT of the charge could not be calculated", error)
		} finally {
			setIsCalculating(false)
		}
	}, [call, getValues, onChanged, replace])

	/** another account: the gross amount of the row (its own and its VAT) is cut by the rule of the new one */
	const onAccountChange = useCallback((index: number) => {
		const rows = getValues("deductions") ?? []
		const row = rows[index]
		const gross = flt(flt(row?.amount) + flt(vatRowOf(rows, index)?.amount), 2)
		if (!row?.account || gross === 0) return
		cut(index, gross)
	}, [cut, getValues])

	const onAmountFocus = useCallback((index: number) => {
		entered.current = flt(getValues("deductions")?.[index]?.amount, 2)
	}, [getValues])

	/** what was typed is gross, whatever the row showed before */
	const onAmountBlur = useCallback((index: number) => {
		const row = getValues("deductions")?.[index]
		const amount = flt(row?.amount, 2)
		if (!row?.account || amount === 0 || amount === entered.current) return
		cut(index, amount)
	}, [cut, getValues])

	/** the VAT goes back into the row it was cut from */
	const removeVat = useCallback((index: number) => {
		const rows = getValues("deductions") ?? []
		const vat = vatRowOf(rows, index - 1)
		if (!vat) return
		const base = rows[index - 1]
		replace([...rows.slice(0, index - 1), { ...base, amount: flt(flt(base.amount) + flt(vat.amount), 2), _is_base_for_vat: false }, ...rows.slice(index + 1)])
		onChanged()
	}, [getValues, onChanged, replace])

	/** removes the chosen rows, each with its VAT; the others keep what was typed in them */
	const removeRows = useCallback((selected: number[]) => {
		const rows = getValues("deductions") ?? []
		replace(rows.filter((_row, index) => !selected.includes(index) && !(selected.includes(index - 1) && vatRowOf(rows, index - 1))))
		onChanged()
	}, [getValues, onChanged, replace])

	return { isCalculating, onAccountChange, onAmountFocus, onAmountBlur, removeVat, removeRows }
}

/** The VAT cut out of the row above: read, never typed. */
export const VatDeductionRow = ({ row, currency, onRemove }: { row: PaymentEntryDeduction, currency: string, onRemove: VoidFunction }) => (
	<TableRow className="bg-surface-blue-1">
		<TableCell />
		<TableCell>
			<div className="flex items-center gap-2">{row.account} <Badge theme="blue">{_("VAT")}</Badge></div>
		</TableCell>
		<TableCell className="text-ink-gray-5">{row.cost_center}</TableCell>
		<TableCell className="text-ink-gray-5">{row.description}</TableCell>
		<TableCell className="text-end">
			<div className="flex items-center justify-end gap-1">
				<span className="font-numeric">{formatCurrency(row.amount, currency)}</span>
				<Tooltip>
					<TooltipTrigger asChild>
						<Button type="button" variant="ghost" size="sm" isIconButton aria-label={_("Remove VAT extraction")} onClick={onRemove}>
							<XIcon />
						</Button>
					</TooltipTrigger>
					<TooltipContent>{_("Remove VAT extraction")}</TooltipContent>
				</Tooltip>
			</div>
		</TableCell>
	</TableRow>
)
