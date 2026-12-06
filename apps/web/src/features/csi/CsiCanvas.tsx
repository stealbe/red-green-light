import { useEffect, useRef } from "react"

/** Repaint rate. The data moves slowly (a column every 10 ms, 6 s on screen): 20 fps looks smooth. */
const FPS = 20

/**
 * A canvas that repaints about 20 times a second from live data without re-rendering React.
 * `draw` receives the CSS size; the backing store is scaled for the device pixel ratio.
 * It does nothing while it is scrolled out of view or the tab is hidden, and it never reads the
 * layout in the loop (the size comes from a ResizeObserver).
 */
export function CsiCanvas({
  draw,
  height,
  testId,
  label,
}: {
  draw: (ctx: CanvasRenderingContext2D, width: number, height: number) => void
  height: number
  testId?: string
  label: string
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const latestDraw = useRef(draw)

  useEffect(() => {
    latestDraw.current = draw
  }, [draw])

  useEffect(() => {
    const element = canvas.current
    const ctx = element?.getContext("2d")
    if (!element || !ctx) return
    let frame = 0
    let last = 0
    let stopped = false
    let visible = true
    let cssWidth = element.clientWidth

    const resize = () => {
      cssWidth = element.clientWidth
      const ratio = window.devicePixelRatio || 1
      const width = Math.max(1, Math.round(cssWidth * ratio))
      const scaled = Math.round(height * ratio)
      if (element.width !== width || element.height !== scaled) {
        element.width = width
        element.height = scaled
      }
    }
    resize()

    const resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(element)
    const visibility = new IntersectionObserver(([entry]) => {
      visible = entry?.isIntersecting ?? true
    })
    visibility.observe(element)

    const loop = (time: number) => {
      if (stopped) return
      frame = requestAnimationFrame(loop)
      if (document.hidden || !visible || cssWidth === 0 || time - last < 1000 / FPS - 2) return
      last = time
      ctx.setTransform(element.width / cssWidth, 0, 0, element.height / height, 0, 0)
      latestDraw.current(ctx, cssWidth, height)
    }
    frame = requestAnimationFrame(loop)
    return () => {
      stopped = true
      cancelAnimationFrame(frame)
      resizeObserver.disconnect()
      visibility.disconnect()
    }
  }, [height])

  return (
    <canvas
      ref={canvas}
      role="img"
      aria-label={label}
      data-testid={testId}
      className="block w-full rounded-md border border-zinc-800 bg-zinc-950"
      style={{ height }}
    />
  )
}
