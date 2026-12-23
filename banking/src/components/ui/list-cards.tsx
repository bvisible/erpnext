//// Neoffice — added file (no upstream equivalent). The rows of a ListView on a phone: a table of nine columns does not fit a screen of
//// 390 px, so each row is a card. What each column becomes follows from what it is in the table, so that a screen has nothing to declare: the first
//// column is the small line at the top (a date, a kind of document), the next text is the title, the amounts are at the right, the other
//// texts are named under the title, and what is drawn by hand (a status, buttons) is the foot. An empty value and an amount of zero are
//// left out. `meta.phone` says it when the order of the columns does not (list-view.tsx).
import { useRef } from "react"
import { type Cell, type Row, flexRender } from "@tanstack/react-table"
import { useVirtualizer } from "@tanstack/react-virtual"
import { cn } from "@/lib/utils"
import type { ListViewColumnMeta, PhonePlace } from "./list-view"

const metaOf = <TData,>(cell: Cell<TData, unknown>) => cell.column.columnDef.meta as ListViewColumnMeta | undefined

const isEmpty = <TData,>(cell: Cell<TData, unknown>) => {
	if (!("accessorKey" in cell.column.columnDef)) return false
	const value = cell.getValue()
	return value === null || value === undefined || value === "" || value === 0
}

const placesOf = <TData,>(cells: Cell<TData, unknown>[]) => {
	const places = new Map<string, PhonePlace>()
	const taken = new Set(cells.map((cell) => metaOf(cell)?.phone).filter(Boolean))
	for (const cell of cells) {
		const meta = metaOf(cell)
		let place: PhonePlace
		if (meta?.phone) place = meta.phone
		else if (meta?.truncate === false) place = "foot"
		else if (meta?.align === "right") place = "amount"
		else if (!taken.has("lead")) place = "lead"
		else if (!taken.has("title")) place = "title"
		else place = "detail"
		taken.add(place)
		places.set(cell.column.id, place)
	}
	return places
}

const Words = <TData,>({ cell }: { cell: Cell<TData, unknown> }) => <>{flexRender(cell.column.columnDef.cell, cell.getContext())}</>

const Name = <TData,>({ cell }: { cell: Cell<TData, unknown> }) => {
	const name = cell.column.columnDef.header
	return typeof name === "string" ? <span className="text-ink-gray-5">{name}</span> : null
}

function Card<TData>({ row, onClick }: { row: Row<TData>; onClick?: (event: React.MouseEvent) => void }) {
	const cells = row.getVisibleCells()
	const places = placesOf(cells)
	const at = (place: PhonePlace) => cells.filter((cell) => places.get(cell.column.id) === place && !isEmpty(cell))
	const amounts = at("amount")
	const details = at("detail")
	const foot = at("foot")

	return (
		<div role="listitem" onClick={onClick} className={cn("flex flex-col gap-2 border-b border-outline-gray-1 py-3", onClick && "cursor-pointer")}>
			<div className="flex items-start justify-between gap-3">
				<div className="flex min-w-0 flex-1 flex-col gap-0.5">
					{at("lead").map((cell) => <div key={cell.id} className="text-xs text-ink-gray-6"><Words cell={cell} /></div>)}
					{at("title").map((cell) => <div key={cell.id} className="line-clamp-3 text-sm text-ink-gray-8 wrap-anywhere"><Words cell={cell} /></div>)}
				</div>
				{amounts.length > 0 && <div className="flex shrink-0 flex-col items-end gap-1">
					{amounts.map((cell, index) => (
						<div key={cell.id} className="flex flex-col items-end text-xs">
							<Name cell={cell} />
							<span className={cn("tabular-nums text-ink-gray-8", index === 0 ? "text-base font-semibold" : "text-sm")}><Words cell={cell} /></span>
						</div>
					))}
				</div>}
			</div>
			{details.length > 0 && <div className="flex flex-col gap-0.5 text-xs text-ink-gray-7">
				{details.map((cell) => (
					<div key={cell.id} className="flex min-w-0 items-baseline gap-1.5">
						<span className="shrink-0"><Name cell={cell} /></span>
						<span className="min-w-0 wrap-anywhere"><Words cell={cell} /></span>
					</div>
				))}
			</div>}
			{foot.length > 0 && <div className="flex flex-wrap items-center justify-between gap-2">
				{foot.map((cell) => <div key={cell.id}><Words cell={cell} /></div>)}
			</div>}
		</div>
	)
}

export function ListCards<TData>({ rows, className, scrollAreaClassName, maxHeight, onRowClick }: {
	rows: Row<TData>[]
	className?: string
	scrollAreaClassName?: string
	maxHeight?: string
	onRowClick?: (row: TData, event: React.MouseEvent) => void
}) {
	const box = useRef<HTMLDivElement>(null)
	const cards = useVirtualizer({
		count: rows.length,
		getScrollElement: () => box.current,
		estimateSize: () => 128,
		overscan: 6,
		getItemKey: (index) => rows[index].id,
	})

	return (
		<div className={cn("flex min-w-0 flex-col", className)}>
			<div ref={box} role="list" className={cn("min-h-0 overflow-y-auto", scrollAreaClassName)} style={{ maxHeight }}>
				<div className="relative w-full" style={{ height: cards.getTotalSize() }}>
					{cards.getVirtualItems().map((item) => (
						<div key={item.key} data-index={item.index} ref={cards.measureElement}
							className="absolute top-0 left-0 w-full" style={{ transform: `translateY(${item.start}px)` }}>
							<Card row={rows[item.index]} onClick={onRowClick && ((event) => onRowClick(rows[item.index].original, event))} />
						</div>
					))}
				</div>
			</div>
		</div>
	)
}
