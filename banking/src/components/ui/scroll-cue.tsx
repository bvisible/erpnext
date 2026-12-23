//// Neoffice — added file (no upstream equivalent). A double chevron says there is more to read below (and, once scrolled, above) in a
//// long window, as the windows of the desk do. It sits in the scrolling content itself, sticky and without a height, so it takes no
//// room: DialogContent is what scrolls (max-h-[90vh] and overflow-y-auto).
import * as React from "react"
import { ChevronsDownIcon, ChevronsUpIcon } from "lucide-react"
import _ from "@/lib/translate"
import { cn } from "@/lib/utils"

const useScrollEdges = (anchor: React.RefObject<HTMLDivElement | null>) => {
  const [edges, setEdges] = React.useState({ up: false, down: false })
  React.useEffect(() => {
    const scroller = anchor.current?.parentElement
    if (!scroller) return
    const update = () => {
      const up = scroller.scrollTop > 8
      const down = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight > 8
      // the same object while nothing changes: an update that draws again would be observed again
      setEdges((current) => (current.up === up && current.down === down ? current : { up, down }))
    }
    update()
    scroller.addEventListener("scroll", update, { passive: true })
    const observer = new ResizeObserver(update)
    observer.observe(scroller)
    Array.from(scroller.children).forEach((child) => observer.observe(child))
    return () => {
      scroller.removeEventListener("scroll", update)
      observer.disconnect()
    }
  }, [anchor])
  return edges
}

export const ScrollCue = ({ direction }: { direction: "up" | "down" }) => {
  const anchor = React.useRef<HTMLDivElement>(null)
  const edges = useScrollEdges(anchor)
  const shown = edges[direction]
  const Icon = direction === "down" ? ChevronsDownIcon : ChevronsUpIcon
  return (
    <div
      ref={anchor}
      data-slot="scroll-cue"
      aria-hidden={!shown}
      className={cn(
        "pointer-events-none sticky z-20 flex h-0 justify-center",
        direction === "down" ? "bottom-24 -mt-4" : "top-2 -mb-4"
      )}
    >
      {shown && (
        <button
          type="button"
          aria-label={direction === "down" ? _("Scroll down") : _("Scroll up")}
          onClick={() => {
            const scroller = anchor.current?.parentElement
            scroller?.scrollBy({ top: (direction === "down" ? 1 : -1) * scroller.clientHeight * 0.8, behavior: "smooth" })
          }}
          className={cn(
            "pointer-events-auto flex size-9 items-center justify-center rounded-full border-2 border-outline-gray-2 bg-surface-modal text-ink-gray-8 shadow-lg hover:bg-surface-gray-1",
            direction === "down" && "-translate-y-full"
          )}
        >
          <Icon className="size-4" />
        </button>
      )}
    </div>
  )
}
