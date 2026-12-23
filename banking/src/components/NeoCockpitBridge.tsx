//// Neoffice — added file (no upstream equivalent). The menu of Neoffice beside this screen, as in every other application
//// (the recipe of NeoCockpitBridge.vue in Wiki, CRM, LMS…). The menu is served by neoffice_theme, React included: no package
//// is added here, so package.json and yarn.lock stay upstream's.
//// Framed in a tab of the desk (lib/embedded.ts), the desk already draws it: the screen comes alone.
import { useEffect, useRef, type ReactNode } from "react"
import { EMBEDDED } from "@/lib/embedded"

const BUNDLE = "/assets/neoffice_theme/js/lib/neocockpit.global.js"

type NeoCockpit = {
	mount: (host: HTMLElement, props: Record<string, unknown>) => void
	unmount: (host: HTMLElement) => void
}

const cockpit = () => (window as unknown as { NeoCockpit?: NeoCockpit }).NeoCockpit

const loadBundle = () =>
	new Promise<void>((resolve, reject) => {
		if (cockpit()) return resolve()
		const version = (window.frappe?.boot as Record<string, unknown> | undefined)?.cockpit_bundle_version ?? "1"
		const script = document.createElement("script")
		script.src = `${BUNDLE}?v=${encodeURIComponent(String(version))}`
		script.onload = () => resolve()
		script.onerror = () => reject(new Error("the menu of Neoffice did not load"))
		document.head.appendChild(script)
	})

export const NeofficeScreen = ({ children }: { children: ReactNode }) => {
	const host = useRef<HTMLDivElement>(null)

	useEffect(() => {
		const element = host.current
		if (EMBEDDED || !element) return
		let gone = false
		loadBundle()
			.then(() => {
				if (gone) return
				element.parentElement?.classList.add("nc-frame-host")
				// the windows are drawn on <body>: they read the height of the bar of a phone from here (neoffice.css)
				document.documentElement.classList.add("neoffice-menu")
				cockpit()?.mount(element, {
					env: "spa",
					layout: "sidebar",
					// the bank is a screen of Finance: its module is the one shown open
					defaultApp: "Finance",
					tabApp: "mint",
				})
			})
			// without the theme the screen stays whole, as upstream draws it: only the menu is missing
			.catch((error) => console.warn("[banking]", error))
		return () => {
			gone = true
			element.parentElement?.classList.remove("nc-frame-host")
			document.documentElement.classList.remove("neoffice-menu")
			cockpit()?.unmount(element)
		}
	}, [])

	//// Framed, a link to a document of the desk opens in the desk, never inside the frame.
	useEffect(() => {
		if (!EMBEDDED) return
		const base = document.createElement("base")
		base.target = "_top"
		document.head.appendChild(base)
		return () => base.remove()
	}, [])

	if (EMBEDDED) return <>{children}</>

	return (
		<div className="neoffice-screen">
			{/* on a phone the menu draws itself as a bar at the top (neoffice.css) */}
			<div ref={host} className="neocockpit-host shrink-0 md:h-full" />
			<div className="neoffice-panel bg-surface-white">{children}</div>
		</div>
	)
}
