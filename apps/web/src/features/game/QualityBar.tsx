import { Button } from "@/components/ui/button"
import { useT } from "@/i18n/useT"
import { cn } from "@/lib/utils"
import { QUALITIES, fieldQuality, useQuality, type Quality } from "./quality"

/**
 * The game field's 3D scene is the costly part of the page, so it comes with a switch and a warning: full,
 * economy, or off. If the frame-rate watchdog lowered the quality by itself it says so here.
 */
export function QualityBar() {
  const t = useT()
  const { quality, notice } = useQuality(fieldQuality)

  return (
    <div className="flex flex-col gap-1.5" data-testid="quality-bar">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-zinc-400" id="quality-label">
          {t("quality.label")}
        </span>
        <div role="group" aria-labelledby="quality-label" className="flex gap-1">
          {QUALITIES.map((q: Quality) => (
            <Button
              key={q}
              type="button"
              size="xs"
              variant={quality === q ? "secondary" : "ghost"}
              aria-pressed={quality === q}
              className={cn(quality === q && "ring-1 ring-zinc-500")}
              onClick={() => fieldQuality.set(q)}
            >
              {t(`quality.${q}`)}
            </Button>
          ))}
        </div>
      </div>
      <p className="text-[11px] text-zinc-500">{t("quality.warning")}</p>
      {notice && (
        <p
          role="status"
          data-testid="quality-notice"
          className="flex items-start justify-between gap-2 rounded-md border border-amber-700/60 bg-amber-950/40 px-2.5 py-1.5 text-xs text-amber-200"
        >
          <span>{t(notice === "lite" ? "quality.autoLite" : "quality.autoOff")}</span>
          <button
            type="button"
            className="shrink-0 underline underline-offset-2"
            onClick={fieldQuality.dismissNotice}
          >
            {t("common.dismiss")}
          </button>
        </p>
      )}
    </div>
  )
}
