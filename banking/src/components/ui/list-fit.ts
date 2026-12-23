//// Neoffice — added file (no upstream equivalent). The columns of a ListView fitted to the place it has. Upstream gives each column a
//// width in pixels and lets the table go past its box: beside our menu, on a laptop, the last columns (the status, the amount, the
//// actions) were out of the screen and nothing said so. Here the columns of text give way, on two lines, before anything goes out of
//// sight. An amount never does: an amount cut short reads as another one. What the person sets by hand stays as she set it.
import type { ColumnDef, ColumnSizingState } from "@tanstack/react-table"
import type { ListViewColumnMeta } from "./list-view"

/** The space between two columns (gap-x-4) and the padding of a row (px-2 on each side). */
export const COLUMN_GAP = 16
export const ROW_PADDING = 16

/** A column of text can be this narrow (two lines of a small text), a date this one. */
const NARROW_TEXT = 88
const NARROW_DATE = 88

export type ListFit = { compact: boolean; sizing: ColumnSizingState }

const LOOSE: ListFit = { compact: false, sizing: {} }

const idOf = (column: { id?: string; accessorKey?: unknown }) => column.id ?? String(column.accessorKey ?? "")

/** A column whose text may go on two lines. */
export const isTextColumn = (meta: ListViewColumnMeta | undefined) =>
	meta?.truncate !== false && meta?.align !== "right" && !meta?.tabularNums

export function fitColumns<TData>(columns: ColumnDef<TData, unknown>[], width: number, defaultSize: number): ListFit {
	if (!width) return LOOSE

	const all = columns.map((column) => {
		const meta = column.meta as ListViewColumnMeta | undefined
		const size = column.size ?? defaultSize
		return { id: idOf(column), size, compact: Math.min(size, meta?.compactSize ?? size), meta }
	})
	const around = Math.max(0, all.length - 1) * COLUMN_GAP + ROW_PADDING
	const natural = all.reduce((sum, column) => sum + column.size, 0)
	if (natural + around <= width) return LOOSE

	let excess = all.reduce((sum, column) => sum + column.compact, 0) + around - width
	const sizing: ColumnSizingState = {}
	for (const column of all) if (column.compact !== column.size) sizing[column.id] = column.compact

	// the dates give what they have too much of, then the columns of text share the rest, each by what it can spare
	const give = (chosen: typeof all, narrow: number) => {
		const spare = chosen.reduce((sum, column) => sum + Math.max(0, column.compact - narrow), 0)
		if (excess <= 0 || spare <= 0) return
		const part = Math.min(1, excess / spare)
		for (const column of chosen) {
			const taken = Math.ceil(Math.max(0, column.compact - narrow) * part)
			if (taken > 0) sizing[column.id] = column.compact - taken
		}
		excess -= spare * part
	}
	const free = all.filter((column) => !column.meta?.gridWidth && column.meta?.truncate !== false && column.meta?.align !== "right")
	give(free.filter((column) => column.meta?.tabularNums), NARROW_DATE)
	give(free.filter((column) => !column.meta?.tabularNums), NARROW_TEXT)

	return { compact: true, sizing }
}
