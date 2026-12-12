import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react"
import { degradeAutomatically, setQuality, useQuality, type Quality } from "@/features/game/quality"
import { hasKey, type MessageKey } from "@/i18n"
import { useT } from "@/i18n/useT"
import { cn } from "@/lib/utils"
import { CHAPTERS, CHAPTER_COUNT, chapterAt, type LightMode, type LightState } from "./chapters"
import { POSTERS, assetUrl } from "./models"

// three.js, the loader and the models are a separate chunk: the page shell does not wait for them.
const ProductScene = lazy(() => import("./ProductScene"))

const LIGHT_MODES: readonly LightMode[] = ["cycle", "green", "red", "off"]
const GLOW: Record<LightState, string> = {
  green: "rgba(34,197,94,0.20)",
  red: "rgba(239,68,68,0.20)",
  off: "rgba(250,250,250,0.04)",
}

/** Keeps "Wi-Fi" on one line: a heading must not break after the hyphen. */
function NoBreak({ text }: { text: string }) {
  return text.split(/(Wi-Fi|ESP32-S3|ESP-NOW|RP-SMA)/).map((part, index) =>
    index % 2 === 1 ? (
      <span key={index} className="whitespace-nowrap">
        {part}
      </span>
    ) : (
      part
    ),
  )
}

type Sheet = "kicker" | "title" | "text" | "metric" | "metricNote" | "chips"
const say = (id: string, part: Sheet) => `story.${id}.${part}` as MessageKey

/**
 * The product story: a tall section with a picture that stays on screen while the chapters change
 * with the scroll. The 3D scene is told only the scroll position, never re-rendered by it: React
 * state changes once per chapter, the camera and the parts move on their own frame loop.
 */
export function ProductStory() {
  const t = useT()
  const { quality, notice } = useQuality()
  const section = useRef<HTMLElement>(null)
  const bar = useRef<HTMLDivElement>(null)
  const progress = useRef(0)
  const lightRef = useRef<LightMode>("cycle")
  const lightOut = useRef<LightState>("green")
  const [chapter, setChapter] = useState(0)
  const [mode, setMode] = useState<LightMode>("cycle")
  const [glow, setGlow] = useState<LightState>("green")
  // Keyed by the quality they were reached at: a new quality builds a new canvas, which has not
  // drawn anything yet and gets a fresh try if the last one could not load the models.
  const [readyFor, setReadyFor] = useState<Quality | null>(null)
  const [failedAt, setFailedAt] = useState<Quality | null>(null)
  // Coming BACK to a quality is a new canvas too (the keyed canvas of the old one is gone): forget
  // what the earlier canvas of that quality reached, or the stand-in picture would hide while
  // nothing is drawn yet. (Adjusting state while rendering, React's way for "reset on change".)
  const [canvasQuality, setCanvasQuality] = useState(quality)
  if (canvasQuality !== quality) {
    setCanvasQuality(quality)
    setReadyFor(null)
    setFailedAt(null)
  }
  const ready = readyFor === quality
  const failed = failedAt === quality

  const threeD = quality !== "off" && !failed

  // The models (and the work of drawing them) are fetched when the story comes near the screen, not
  // at load: someone who follows a link to the demo, or has scrolled past, never pays for them.
  const [near, setNear] = useState(false)
  useEffect(() => {
    const el = section.current
    if (!el) return
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setNear(true)
          observer.disconnect()
        }
      },
      { rootMargin: "400px" },
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  const mounted3D = threeD && near

  // scroll position -> progress (a ref) and the chapter (state, only when it changes)
  useEffect(() => {
    const el = section.current
    if (!el) return
    let raf = 0
    const update = () => {
      raf = 0
      const rect = el.getBoundingClientRect()
      const span = rect.height - window.innerHeight
      const p = span > 0 ? Math.min(1, Math.max(0, -rect.top / span)) : 0
      progress.current = p
      if (bar.current) bar.current.style.transform = `scaleX(${p})`
      const next = chapterAt(p)
      setChapter((current) => (current === next ? current : next))
    }
    const schedule = () => {
      if (!raf) raf = requestAnimationFrame(update)
    }
    update()
    window.addEventListener("scroll", schedule, { passive: true })
    window.addEventListener("resize", schedule)
    return () => {
      window.removeEventListener("scroll", schedule)
      window.removeEventListener("resize", schedule)
      if (raf) cancelAnimationFrame(raf)
    }
  }, [])

  // the glow behind the picture follows the lights (a few times a second is plenty)
  useEffect(() => {
    const id = window.setInterval(() => {
      const next = threeD && ready ? lightOut.current : mode === "off" ? "off" : "green"
      setGlow((current) => (current === next ? current : next))
    }, 200)
    return () => window.clearInterval(id)
  }, [threeD, ready, mode])

  const chooseLight = (next: LightMode) => {
    lightRef.current = next
    setMode(next)
  }

  const onLight = useCallback((state: LightState) => {
    lightOut.current = state
  }, [])
  const onReady = useCallback(() => setReadyFor(quality), [quality])
  const onError = useCallback(() => setFailedAt(quality), [quality])

  const current = CHAPTERS[chapter]
  const showPoster = !threeD || !ready

  return (
    <section
      ref={section}
      id="product"
      aria-label={t("story.label")}
      className="relative"
      style={{ height: `${CHAPTER_COUNT * 90}svh` }}
    >
      <div className="sticky top-0 h-svh overflow-hidden" data-testid="product-stage">
        {/* the glow behind the devices: the colour of the lit lens */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 transition-[background] duration-700"
          style={{
            background: `radial-gradient(60% 55% at 68% 52%, ${GLOW[glow]}, transparent 70%)`,
          }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 flex items-center justify-end overflow-hidden pr-[2vw] text-[34vw] leading-none font-black tracking-tighter text-white/[0.025] select-none"
        >
          RLGL
        </div>

        {/* stand-in pictures: shown while the models load, or instead of them */}
        <img
          key={current.poster}
          src={assetUrl(POSTERS[current.poster])}
          alt={t(`story.poster.${current.poster}` as MessageKey)}
          decoding="async"
          data-testid="product-poster"
          className={cn(
            "absolute top-[12svh] right-0 h-[70svh] w-full object-contain object-bottom transition-opacity duration-700 md:right-[3vw] md:w-[52vw]",
            showPoster ? "opacity-90" : "opacity-0",
          )}
        />

        {mounted3D && (
          <div
            role="img"
            aria-label={t("story.stage")}
            className={cn(
              "absolute inset-0 transition-opacity duration-700",
              ready ? "opacity-100" : "opacity-0",
            )}
          >
            <Suspense fallback={null}>
              <ProductScene
                progressRef={progress}
                lightRef={lightRef}
                onLight={onLight}
                quality={quality as "full" | "lite"}
                onSlow={degradeAutomatically}
                onReady={onReady}
                onError={onError}
              />
            </Suspense>
          </div>
        )}

        {/* the chapters: all of them are in the page, only the current one is visible */}
        <div className="pointer-events-none absolute inset-x-4 bottom-24 md:inset-x-auto md:top-1/2 md:bottom-auto md:left-[max(2rem,5vw)] md:w-[min(36rem,46vw)] md:-translate-y-1/2">
          {CHAPTERS.map((c, index) => {
            const active = index === chapter
            const hero = c.id === "intro"
            const chips = t(say(c.id, "chips")).split("|").filter(Boolean)
            const metric = hasKey(say(c.id, "metric")) ? t(say(c.id, "metric")) : ""
            const Heading = hero ? "h1" : "h2"
            return (
              <article
                key={c.id}
                aria-hidden={!active && !hero}
                inert={!active}
                data-testid={`chapter-${c.id}`}
                className={cn(
                  "absolute inset-x-0 bottom-0 transition-all duration-500 md:top-1/2 md:bottom-auto md:-translate-y-1/2",
                  active
                    ? "translate-y-0 opacity-100"
                    : "translate-y-3 opacity-0 md:translate-y-[-47%]",
                  hero
                    ? ""
                    : "pointer-events-auto max-w-[27rem] rounded-2xl border border-zinc-800 bg-zinc-950/75 p-5 backdrop-blur-md md:p-6",
                )}
              >
                <p className="font-mono text-xs tracking-wide text-amber-400 uppercase">
                  {t(say(c.id, "kicker"))}
                </p>
                <Heading
                  className={cn(
                    "mt-2 font-semibold tracking-tight text-white",
                    hero ? "text-5xl leading-[1.02] font-bold md:text-7xl" : "text-2xl md:text-3xl",
                  )}
                >
                  <NoBreak text={t(say(c.id, "title"))} />
                </Heading>
                <p
                  className={cn(
                    "mt-3 text-zinc-300",
                    hero ? "max-w-md text-base" : "text-sm leading-relaxed",
                  )}
                >
                  <NoBreak text={t(say(c.id, "text"))} />
                </p>
                {metric && (
                  <p className="mt-4 flex items-baseline gap-2 border-t border-zinc-800 pt-4">
                    <span className="text-2xl font-semibold tracking-tight text-white md:text-3xl">
                      {metric}
                    </span>
                    <span className="font-mono text-xs text-zinc-400">
                      {t(say(c.id, "metricNote"))}
                    </span>
                  </p>
                )}
                {chips.length > 0 && (
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {chips.map((chip) => (
                      <li
                        key={chip}
                        className="rounded-md border border-zinc-700 bg-zinc-900/80 px-2 py-1 text-xs text-zinc-200"
                      >
                        {chip}
                      </li>
                    ))}
                  </ul>
                )}
                {hero && (
                  <p className="mt-6 font-mono text-xs tracking-wide text-zinc-500 uppercase">
                    {t("story.scroll")} ↓
                  </p>
                )}
              </article>
            )
          })}
        </div>

        {/* soft edges: the model fades out under the navigation and under the progress bar */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-zinc-950 to-transparent"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-zinc-950 via-zinc-950/70 to-transparent"
        />

        {/* bottom bar: where we are in the story, and the light switch */}
        <div className="absolute inset-x-4 bottom-4 flex items-center gap-4 md:inset-x-[max(2rem,5vw)] md:bottom-6">
          <span
            className="font-mono text-xs whitespace-nowrap text-zinc-500"
            data-testid="story-counter"
          >
            {String(chapter).padStart(2, "0")} / {String(CHAPTER_COUNT - 1).padStart(2, "0")}
          </span>
          <div className="h-px flex-1 bg-zinc-800">
            <div
              ref={bar}
              className="h-px origin-left bg-zinc-100"
              style={{ transform: "scaleX(0)" }}
            />
          </div>
          {threeD ? (
            <div role="group" aria-label={t("story.light.label")} className="flex gap-1.5">
              {LIGHT_MODES.map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  onClick={() => chooseLight(m)}
                  className={cn(
                    "flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs transition-colors",
                    mode === m
                      ? "border-zinc-100 bg-zinc-100 text-zinc-900"
                      : "border-zinc-700 text-zinc-300 hover:bg-zinc-800",
                  )}
                >
                  {(m === "green" || m === "red") && (
                    <span
                      aria-hidden="true"
                      className={cn(
                        "size-2 rounded-full",
                        m === "green" ? "bg-green-500" : "bg-red-500",
                      )}
                    />
                  )}
                  {t(`story.light.${m}` as MessageKey)}
                </button>
              ))}
            </div>
          ) : (
            quality === "off" && (
              <button
                type="button"
                data-testid="story-enable-3d"
                onClick={() => setQuality("lite")}
                className="rounded-full border border-zinc-600 px-3 py-1 text-xs text-zinc-200 hover:bg-zinc-800"
              >
                {t("story.off.enable")}
              </button>
            )
          )}
        </div>

        {(failed || notice) && (
          <p
            data-testid="story-notice"
            className="absolute top-20 right-4 max-w-xs rounded-md border border-amber-700/60 bg-amber-950/60 px-3 py-2 text-xs text-amber-200"
          >
            {failed ? t("story.failed") : t("story.autoDegraded")}
          </p>
        )}
        {mounted3D && !ready && (
          <p
            className="absolute right-4 bottom-16 font-mono text-xs text-zinc-500"
            aria-live="polite"
          >
            {t("story.loading")}
          </p>
        )}
      </div>
    </section>
  )
}
