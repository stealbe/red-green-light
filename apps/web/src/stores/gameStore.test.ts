import { beforeEach, describe, expect, it } from "vitest"
import { setBackend, type Backend } from "@/services/backend"
import type { DeviceStatus, ServerEvent, SourceMode } from "@/types/contracts"
import { useGameStore } from "./gameStore"

const down: DeviceStatus = { connected: false, display: null, errorCode: "LINK_DOWN" }
const up: DeviceStatus = { connected: true, display: null, errorCode: null }
const upStatus = up
const downStatus = down

function deviceEvent(sequence: number, data: DeviceStatus): ServerEvent {
  return {
    schemaVersion: 1,
    type: "device.updated",
    sequence,
    sessionId: "s-1",
    timestampMs: 0,
    data,
  } as ServerEvent
}

/** A backend whose answer to "set the link" is released by the test, when it wants. */
function backendWithSlowLink() {
  let release: (status: DeviceStatus) => void = () => {}
  const answer = new Promise<DeviceStatus>((resolve) => {
    release = resolve
  })
  const backend = {
    setVirtualLink: () => answer,
    getDevice: () => answer,
  } as unknown as Backend
  setBackend(backend)
  return release
}

beforeEach(() => {
  // events must follow one another (a gap makes the store ask for a resync and drop the event)
  useGameStore.setState({ device: null, lastSequence: 0, busy: false, commandError: null })
})

describe("the answer to a device request versus the device.updated event", () => {
  it("never overwrites an event that arrived while the request was in flight", async () => {
    const release = backendWithSlowLink()
    useGameStore.getState().applyEvent(deviceEvent(1, down))

    const pending = useGameStore.getState().setLink(true)
    // the server reconnected and said so over the WebSocket...
    useGameStore.getState().applyEvent(deviceEvent(2, up))
    // ...and only then does the (older) answer of the request arrive
    release(down)
    await pending

    expect(useGameStore.getState().device?.connected).toBe(true)
  })

  it("uses the answer when no event came in between (no WebSocket, or nothing changed)", async () => {
    const release = backendWithSlowLink()
    const pending = useGameStore.getState().setLink(false)
    release(down)
    await pending
    expect(useGameStore.getState().device).toEqual(down)
  })

  it("the same holds for the first load of the device state", async () => {
    const release = backendWithSlowLink()
    const pending = useGameStore.getState().loadDevice()
    useGameStore.getState().applyEvent(deviceEvent(1, up))
    release(down)
    await pending
    expect(useGameStore.getState().device?.connected).toBe(true)
  })
})

/** A backend whose every device request is answered when the test says so, in any order. */
function backendWithManualAnswers() {
  const answers: ((status: DeviceStatus) => void)[] = []
  const next = () => new Promise<DeviceStatus>((resolve) => answers.push(resolve))
  setBackend({ setVirtualLink: next, getDevice: next } as unknown as Backend)
  return answers
}

describe("overlapping device requests", () => {
  const older: DeviceStatus = { connected: false, display: null, errorCode: "OLDER" }
  const newer: DeviceStatus = { connected: true, display: null, errorCode: "NEWER" }

  it("the newer answer wins when the older one comes back last", async () => {
    const answers = backendWithManualAnswers()
    const first = useGameStore.getState().loadDevice()
    const second = useGameStore.getState().loadDevice()
    answers[1](newer)
    await second
    answers[0](older)
    await first
    expect(useGameStore.getState().device).toEqual(newer)
  })

  it("the newer answer wins when the older one comes back first", async () => {
    const answers = backendWithManualAnswers()
    const first = useGameStore.getState().loadDevice()
    const second = useGameStore.getState().loadDevice()
    answers[0](older)
    await first
    answers[1](newer)
    await second
    expect(useGameStore.getState().device).toEqual(newer)
  })

  it("an event between them still beats both answers", async () => {
    const answers = backendWithManualAnswers()
    const first = useGameStore.getState().loadDevice()
    const second = useGameStore.getState().loadDevice()
    answers[0](older)
    await first
    useGameStore.getState().applyEvent(deviceEvent(1, up))
    answers[1](newer)
    await second
    expect(useGameStore.getState().device).toEqual(up)
  })
})

describe("the sources the panel offers", () => {
  it("are the ones the server reports (a CSI source when it was started with one)", async () => {
    setBackend({ getSourceModes: async () => ["mock", "replay", "physical"] } as unknown as Backend)
    await useGameStore.getState().loadSourceModes()
    expect(useGameStore.getState().sourceModes).toEqual(["mock", "replay", "physical"])
  })

  it("an older answer (from before a reconnect) never replaces a newer one", async () => {
    const answers: ((modes: SourceMode[]) => void)[] = []
    setBackend({
      getSourceModes: () => new Promise<SourceMode[]>((resolve) => answers.push(resolve)),
    } as unknown as Backend)
    const older = useGameStore.getState().loadSourceModes()
    const newer = useGameStore.getState().loadSourceModes()
    answers[1](["mock", "replay"])
    await newer
    answers[0](["mock", "replay", "physical"])
    await older
    expect(useGameStore.getState().sourceModes).toEqual(["mock", "replay"])
  })

  it("link changes reach the server one after the other, in the order they were made", async () => {
    const sent: boolean[] = []
    const answers: (() => void)[] = []
    setBackend({
      setVirtualLink: (up: boolean) => {
        sent.push(up)
        return new Promise<DeviceStatus>((resolve) =>
          answers.push(() => resolve(up ? upStatus : downStatus)),
        )
      },
    } as unknown as Backend)
    useGameStore.setState({ busy: false })
    const first = useGameStore.getState().setLink(false)
    const second = useGameStore.getState().setLink(true)
    await Promise.resolve()
    expect(sent).toEqual([false]) // the second waits for the first answer
    answers[0]()
    await first
    await new Promise((r) => setTimeout(r, 0))
    expect(sent).toEqual([false, true])
    answers[1]()
    await second
    expect(useGameStore.getState().device?.connected).toBe(true)
  })

  it("fall back to mock and replay with an older server that cannot say", async () => {
    useGameStore.setState({ sourceModes: ["mock", "replay", "physical"] })
    setBackend({
      getSourceModes: async () => {
        throw new Error("404")
      },
    } as unknown as Backend)
    await useGameStore.getState().loadSourceModes()
    expect(useGameStore.getState().sourceModes).toEqual(["mock", "replay"])
  })
})
