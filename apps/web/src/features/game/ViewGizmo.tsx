import { HouseIcon } from "lucide-react"
import type { MutableRefObject } from "react"
import { useT } from "@/i18n/useT"
import type { MessageKey } from "@/i18n"
import type { ViewApi, ViewName } from "./FieldView"

const AXES: { view: ViewName; letter: string; color: string; key: MessageKey }[] = [
  { view: "x", letter: "X", color: "text-red-400 border-red-500/60", key: "view.x" },
  { view: "y", letter: "Y", color: "text-green-400 border-green-500/60", key: "view.y" },
  { view: "z", letter: "Z", color: "text-sky-400 border-sky-500/60", key: "view.z" },
]

/** Axis buttons for the 3D view (top-right): X, Y, Z snap the camera; the house resets it. */
export function ViewGizmo({ viewRef }: { viewRef: MutableRefObject<ViewApi | null> }) {
  const t = useT()
  const snap = (view: ViewName) => viewRef.current?.snap(view)
  const base =
    "grid size-8 place-items-center rounded-full border bg-zinc-950/80 text-xs font-bold backdrop-blur-sm transition-colors hover:bg-zinc-800 focus-visible:ring-2 focus-visible:ring-zinc-400 focus-visible:outline-none"

  return (
    <div
      className="absolute top-3 right-3 flex flex-col items-center gap-1.5"
      data-testid="view-gizmo"
    >
      {AXES.map(({ view, letter, color, key }) => (
        <button
          key={view}
          type="button"
          className={`${base} ${color}`}
          aria-label={t(key)}
          title={t(key)}
          onClick={() => snap(view)}
        >
          {letter}
        </button>
      ))}
      <button
        type="button"
        className={`${base} border-zinc-600 text-zinc-200`}
        aria-label={t("view.home")}
        title={t("view.home")}
        onClick={() => snap("home")}
      >
        <HouseIcon className="size-4" />
      </button>
    </div>
  )
}
