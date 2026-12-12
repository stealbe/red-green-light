import { useThree } from "@react-three/fiber"
import { useEffect, useRef } from "react"
import { FrameGaps, FrameWatch } from "../quality"

/**
 * Drives the rendering. The scene is only redrawn on demand, at most `fps` times a second, and not
 * at all while it is scrolled out of view or the tab is hidden: a continuous 60 fps WebGL loop is
 * what makes a page hot and slow on a modest device. It also watches how fast frames really come
 * out and asks for a cheaper quality (once) when the device cannot keep up.
 *
 * With `isBusy` the scene is also left alone while nothing on it changes (a still picture costs no
 * frames); a scene that animates all the time simply does not pass it. Only frames drawn one right
 * after the other are timed (see FrameGaps): a pause between two scrolls is not a slow frame.
 */
export function FrameDriver({
  fps,
  slowMs,
  onSlow,
  isBusy,
}: {
  fps: number
  slowMs: number
  onSlow: () => void
  isBusy?: () => boolean
}) {
  const invalidate = useThree((s) => s.invalidate)
  const dom = useThree((s) => s.gl.domElement)
  const slow = useRef(onSlow)
  const busy = useRef(isBusy)

  useEffect(() => {
    slow.current = onSlow
    busy.current = isBusy
  }, [onSlow, isBusy])

  useEffect(() => {
    let visible = true
    let raf = 0
    let last = 0
    const gaps = new FrameGaps()
    const watch = new FrameWatch(slowMs)
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry?.isIntersecting ?? true
    })
    observer.observe(dom)
    const interval = 1000 / fps
    const tick = (time: number) => {
      raf = requestAnimationFrame(tick)
      if (document.hidden || !visible) return gaps.pause()
      if (time - last < interval - 2) return // the frame-rate cap, not a pause
      if (busy.current && !busy.current()) return gaps.pause() // nothing is changing
      last = time
      const gap = gaps.draw(time)
      if (gap !== null && watch.push(gap)) slow.current()
      invalidate()
    }
    raf = requestAnimationFrame(tick)
    return () => {
      cancelAnimationFrame(raf)
      observer.disconnect()
    }
  }, [fps, slowMs, invalidate, dom])

  return null
}
