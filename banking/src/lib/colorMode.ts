//// Neoffice — added file (no upstream equivalent). Light or dark is chosen once for the whole of Neoffice. The menu writes the
//// choice on <html> (data-theme-mode: automatic, light, dark; data-theme: light, dark), and this screen reads it there, so a
//// change made in the menu is seen at once. Upstream reads the user's desk_theme when the page opens and nothing after.
//// Framed in a tab of the desk, the attributes read are the desk's: the frame has no menu of its own.
//// index.html writes the same two attributes before anything is drawn.
export type ColorMode = "automatic" | "light" | "dark"

const KEY = "neocockpit-colormode"

/** The <html> the menu writes on: the desk's around the frame, else this page's. */
const chosenOn = (): HTMLElement => {
	try {
		if (window.parent !== window && window.parent.document.documentElement.hasAttribute("data-theme")) {
			return window.parent.document.documentElement
		}
	} catch {
		// a frame of another origin: this page decides alone
	}
	return document.documentElement
}

const systemIsDark = () => window.matchMedia("(prefers-color-scheme: dark)").matches

export const readColorMode = (): ColorMode => {
	const mode = chosenOn().getAttribute("data-theme-mode")
	return mode === "light" || mode === "dark" ? mode : "automatic"
}

export const isDark = (): boolean => {
	const mode = readColorMode()
	if (mode !== "automatic") return mode === "dark"
	return systemIsDark()
}

/** The person chooses on this screen: the same choice as in the menu, for every application. */
export const writeColorMode = (mode: ColorMode) => {
	try {
		window.localStorage.setItem(KEY, mode === "automatic" ? "system" : mode)
	} catch {
		// storage refused: the choice lasts as long as the page
	}
	const page = chosenOn()
	page.setAttribute("data-theme-mode", mode)
	page.setAttribute("data-theme", isDark() ? "dark" : "light")
	// the menu follows the storage, which only tells the other documents: the one that holds it is told by hand
	const view = page.ownerDocument.defaultView ?? window
	view.dispatchEvent(new StorageEvent("storage", { key: KEY }))
}

/** Calls back when the menu or the system changes the mode. Two attributes of one element are watched, nothing is polled. */
export const onColorModeChange = (callback: () => void): (() => void) => {
	const observer = new MutationObserver(callback)
	observer.observe(chosenOn(), { attributes: true, attributeFilter: ["data-theme", "data-theme-mode"] })
	const system = window.matchMedia("(prefers-color-scheme: dark)")
	system.addEventListener("change", callback)
	return () => {
		observer.disconnect()
		system.removeEventListener("change", callback)
	}
}
