//// Neoffice — added file (no upstream equivalent). What fills the screen of a phone is closed by the back button of the phone too: the
//// page keeps one entry of the history while it is open, and takes it away when it is closed another way.
import { useCallback, useEffect, useRef } from "react"

const MARK = "neofficePane"

const marked = () => !!(window.history.state as Record<string, unknown> | null)?.[MARK]

/** `open`: the pane is on screen. `onBack`: closes it. Returns what a « Back » button on the pane calls. */
export const useBackButton = (open: boolean, onBack: () => void) => {
	const close = useRef(onBack)
	useEffect(() => {
		close.current = onBack
	}, [onBack])

	useEffect(() => {
		if (!open) return
		// the state of the router is kept as it is: going back to the same address moves nothing for it
		window.history.pushState({ ...(window.history.state ?? {}), [MARK]: true }, "")
		const onPop = () => close.current()
		window.addEventListener("popstate", onPop)
		return () => {
			window.removeEventListener("popstate", onPop)
			// closed by the page itself (the last line dealt with, another filter): its entry goes. Closed by the back button, or left
			// for another page, the entry on top is not ours any more.
			if (marked()) window.history.back()
		}
	}, [open])

	return useCallback(() => {
		if (marked()) window.history.back()
		else close.current()
	}, [])
}
