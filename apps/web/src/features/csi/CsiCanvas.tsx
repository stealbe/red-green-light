import { useEffect, useRef } from "react"

/**
 * A canvas that repaints about 30 times a second from live data without re-rendering React.
 * `draw` receives the CSS size; the backing store is scaled for the device pixel ratio.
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

    const resize = () => {
      const ratio = window.devicePixelRatio || 1
      const width = Math.max(1, Math.round(element.clientWidth * ratio))
      const scaled = Math.round(height * ratio)
      if (element.width !== width || element.height !== scaled) {
        element.width = width
        element.height = scaled
      }
    }
    const loop = (time: number) => {
      if (stopped) return
      frame = requestAnimationFrame(loop)
      if (time - last < 33) return
      last = time
      resize()
      ctx.setTransform(element.width / element.clientWidth, 0, 0, element.height / height, 0, 0)
      latestDraw.current(ctx, element.clientWidth, height)
    }
    frame = requestAnimationFrame(loop)
    return () => {
      stopped = true
      cancelAnimationFrame(frame)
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
