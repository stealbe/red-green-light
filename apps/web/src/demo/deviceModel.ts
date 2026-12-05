import type {
  DeviceDisplay,
  DeviceStatus,
  GameSnapshot,
  LightState,
  RoundEndReason,
  SoundCue,
} from "@/types/contracts"

/**
 * Browser-side illustration of the virtual traffic-light controller. It mirrors the mapping of
 * apps/backend/services/device_supervisor.py (build_display / cue_for_entering) for the landing
 * demo; the real device and its tests live in the backend and the firmware.
 */

const FINISH_MESSAGE: Record<RoundEndReason, string> = {
  winner: "WINNER",
  violation: "VIOLATION",
  all_eliminated: "ALL OUT",
  timeout: "TIME UP",
  stopped: "STOPPED",
  source_unavailable: "NO SIGNAL",
}

export function buildDisplay(snapshot: GameSnapshot, cue: SoundCue = "none"): DeviceDisplay {
  const remaining =
    snapshot.phaseEndsAtSessionMs !== null && snapshot.sessionTimeMs !== null
      ? Math.max(0, snapshot.phaseEndsAtSessionMs - snapshot.sessionTimeMs)
      : null
  let light: LightState =
    snapshot.phase === "green"
      ? "green"
      : snapshot.phase === "red" || snapshot.phase === "red_grace"
        ? "red" // red indication in the grace period; the penalty only starts at RED
        : "off"
  let message: string | null = null
  let winnerId: string | null = null
  if (snapshot.phase === "finished" && snapshot.result) {
    const { reason } = snapshot.result
    message = FINISH_MESSAGE[reason]
    winnerId = snapshot.result.winnerId
    if (reason === "winner") {
      light = "green"
      message = winnerId ? `WINNER ${winnerId}` : "FINISH"
    } else if (reason === "violation") {
      light = "red"
    }
  }
  return { light, phase: snapshot.phase, remainingMs: remaining, soundCue: cue, message, winnerId }
}

/** One-shot sound for a phase that was just entered. */
export function cueForEntering(snapshot: GameSnapshot): SoundCue {
  if (snapshot.phase === "green") return "green"
  if (snapshot.phase === "red_grace") return "red"
  if (snapshot.phase === "finished" && snapshot.result) {
    if (snapshot.result.reason === "winner") return "finish"
    if (snapshot.result.reason === "violation") return "violation"
  }
  return "none"
}

export function safeDisplay(snapshot: GameSnapshot | null): DeviceDisplay {
  return {
    light: "off",
    phase: snapshot?.phase ?? "idle",
    remainingMs: null,
    soundCue: "none",
    message: "SIGNAL LOST",
    winnerId: null,
  }
}

export interface DeviceUpdate {
  status: DeviceStatus
  /** Momentary updates (a sound cue) are published even if the display did not change. */
  momentary: boolean
}

/** Desired-state device: mode A drives it, mode B leaves it unused, link loss shows a safe state. */
export class VirtualDevice {
  private connected = true
  private display: DeviceDisplay | null = null
  private errorCode: string | null = null
  private phaseKey: string | null = null
  private latest: GameSnapshot | null = null

  status(): DeviceStatus {
    return { connected: this.connected, display: this.display, errorCode: this.errorCode }
  }

  /** A new authoritative snapshot; returns the update to publish, if any. */
  onSnapshot(snapshot: GameSnapshot): DeviceUpdate | null {
    this.latest = snapshot
    if (!this.connected) return null // the latest state is re-sent after the link returns
    return this.apply(snapshot, this.cueOnEntry(snapshot))
  }

  /** A violation while the round continues (mode A) beeps without changing the display. */
  onViolation(): DeviceUpdate | null {
    if (!this.connected || !this.latest || this.latest.gameMode === "B") return null
    return this.apply(this.latest, "violation")
  }

  setLink(up: boolean): DeviceUpdate {
    if (up === this.connected) return { status: this.status(), momentary: false }
    this.connected = up
    if (up) {
      this.errorCode = null
      this.display = null
      const resent = this.latest ? this.apply(this.latest, "none") : null // no stale sound
      return resent ?? { status: this.status(), momentary: false }
    }
    this.display = safeDisplay(this.latest)
    this.errorCode = "LINK_DOWN"
    return { status: this.status(), momentary: false }
  }

  private cueOnEntry(snapshot: GameSnapshot): SoundCue {
    const key = `${snapshot.sessionId}:${snapshot.phase}`
    if (key === this.phaseKey) return "none"
    this.phaseKey = key
    return cueForEntering(snapshot)
  }

  private apply(snapshot: GameSnapshot, cue: SoundCue): DeviceUpdate | null {
    if (snapshot.gameMode === "B") {
      if (this.display === null) return null
      this.display = null
      return { status: this.status(), momentary: false }
    }
    this.display = buildDisplay(snapshot, cue)
    this.errorCode = null
    return { status: this.status(), momentary: cue !== "none" }
  }
}
