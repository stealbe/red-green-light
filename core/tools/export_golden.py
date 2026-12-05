"""Export golden traces of the Python game engine to ``simulation/golden/*.json``.

A trace is a list of steps (start / advance / observe / ...) with the exact events and state the
reference engine produced after each one. The TypeScript port used by the landing-page demo
(``apps/web/src/engine``) must reproduce every trace; CI regenerates the files and fails on any
difference, so the two implementations cannot drift apart silently.

All traces use ``min == max`` phase durations: the random schedule is a seeded Mersenne Twister in
Python and a different PRNG in the browser, so only deterministic schedules are comparable.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    MotionState,
    ObservationQuality,
    ObservationScope,
)
from rlgl_core.contracts.game import GameSession
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.game.clock import ManualClock
from rlgl_core.game.engine import GameEngine
from rlgl_core.game.events import (
    DomainEvent,
    GameReset,
    GameStarted,
    PhaseChanged,
    PlayerUpdated,
    RoundFinished,
    ViolationDetected,
)
from rlgl_core.game.exceptions import (
    InvalidPhaseError,
    InvalidRosterError,
    InvalidTransitionError,
    UnsupportedOperationError,
)

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = ROOT / "simulation" / "scenarios"
OUT = ROOT / "simulation" / "golden"
CLOCK_START_MS = 100_000
SESSION_ID = "s-1"

BASE_TIMING: dict[str, Any] = {
    "countdown_ms": 1000,
    "green_min_ms": 2000,
    "green_max_ms": 2000,
    "red_grace_ms": 500,
    "red_min_ms": 1000,
    "red_max_ms": 1000,
    "round_timeout_ms": 60000,
    "observation_max_age_ms": 1000,
    "unknown_abort_ms": 5000,
    "seed": 1,
}
# With BASE_TIMING: COUNTDOWN [0,1000) GREEN [1000,3000) GRACE [3000,3500) RED [3500,4500)
# GREEN [4500,6500) GRACE [6500,7000) RED [7000,8000) ...


def make_config(**overrides: Any) -> GameConfig:
    return GameConfig(**{**BASE_TIMING, **overrides})


def error_code(exc: Exception) -> str:
    if isinstance(exc, InvalidPhaseError):
        return "INVALID_PHASE"
    if isinstance(exc, UnsupportedOperationError):
        return "UNSUPPORTED_OPERATION"
    if isinstance(exc, InvalidRosterError):
        return "INVALID_ROSTER"
    if isinstance(exc, InvalidTransitionError):
        return "INVALID_TRANSITION"
    if isinstance(exc, ValueError):
        return "VALUE_ERROR"
    raise exc


def player_json(player: Any) -> dict[str, Any]:
    return {
        "id": player.player_id,
        "trackId": player.track_id,
        "status": player.status.value,
        "motion": player.motion.value,
        "quality": player.quality.value,
        "zoneId": player.zone_id,
        "position": None
        if player.position is None
        else {"x": player.position.x, "y": player.position.y},
    }


def result_json(result: Any) -> dict[str, Any] | None:
    if result is None:
        return None
    return {
        "reason": result.reason.value,
        "winnerId": result.winner_id,
        "finishedAtMs": result.finished_at_session_ms,
    }


def event_json(event: DomainEvent) -> dict[str, Any]:
    match event:
        case GameStarted():
            return {
                "type": "gameStarted",
                "atMs": event.session_time_ms,
                "sessionId": event.session_id,
            }
        case PhaseChanged():
            return {
                "type": "phaseChanged",
                "atMs": event.session_time_ms,
                "phase": event.phase.type.value,
                "startedAtMs": event.phase.started_at_session_ms,
                "endsAtMs": event.phase.ends_at_session_ms,
            }
        case PlayerUpdated():
            return {
                "type": "playerUpdated",
                "atMs": event.session_time_ms,
                "player": player_json(event.player),
            }
        case ViolationDetected():
            return {
                "type": "violation",
                "atMs": event.session_time_ms,
                "playerId": event.player_id,
                "observationId": event.observation_id,
            }
        case RoundFinished():
            return {
                "type": "roundFinished",
                "atMs": event.session_time_ms,
                **result_json(event.result),  # type: ignore[arg-type]
            }
        case GameReset():
            return {"type": "gameReset", "atMs": event.session_time_ms}
    raise TypeError(f"Unknown event {event!r}")


def state_json(session: GameSession, session_time_ms: int) -> dict[str, Any]:
    return {
        "sessionId": session.session_id,
        "sessionTimeMs": session_time_ms,
        "phase": session.phase.type.value,
        "phaseStartedAtMs": session.phase.started_at_session_ms,
        "phaseEndsAtMs": session.phase.ends_at_session_ms,
        "roundEndsAtMs": session.round_ends_at_session_ms,
        "revision": session.revision,
        "players": [player_json(p) for p in session.players],
        "result": result_json(session.result),
    }


class Trace:
    """Drives the reference engine and records every step with its outcome."""

    def __init__(self, name: str, description: str, config: GameConfig) -> None:
        self.name = name
        self.description = description
        self.config = config
        self.clock = ManualClock(CLOCK_START_MS)
        self.engine = GameEngine("s-0", config, self.clock)
        self.entries: list[dict[str, Any]] = []
        self._obs_counter = 0

    # ----------------------------------------------------------------- recording

    def _record(self, step: dict[str, Any], action: Callable[[], tuple[DomainEvent, ...]]) -> None:
        error: str | None = None
        events: tuple[DomainEvent, ...] = ()
        try:
            events = action()
        except Exception as exc:  # mapped to a stable code; unknown ones re-raise
            error = error_code(exc)
        self.entries.append(
            {
                "step": step,
                "expect": {
                    "error": error,
                    "events": [event_json(e) for e in events],
                    "state": state_json(self.engine.get_state(), self.engine.session_time_ms()),
                },
            }
        )

    # --------------------------------------------------------------------- steps

    def start(self, roster: list[str] | None = None) -> "Trace":
        step = {"op": "start", "roster": roster, "sessionId": SESSION_ID}
        self._record(step, lambda: self.engine.start(roster=roster, session_id=SESSION_ID))
        return self

    def bind(self, player_id: str, track_id: str) -> "Trace":
        step = {"op": "bind", "playerId": player_id, "trackId": track_id}
        self._record(step, lambda: self.engine.bind_track(player_id, track_id))
        return self

    def advance(self, ms: int) -> "Trace":
        def action() -> tuple[DomainEvent, ...]:
            self.clock.advance(ms)
            return self.engine.tick()

        self._record({"op": "advance", "ms": ms}, action)
        return self

    def wait(self, ms: int) -> "Trace":
        """Let time pass WITHOUT ticking: due deadlines stay pending until the next call."""

        def action() -> tuple[DomainEvent, ...]:
            self.clock.advance(ms)
            return ()

        self._record({"op": "wait", "ms": ms}, action)
        return self

    def advance_to(self, session_ms: int) -> "Trace":
        return self.advance(max(0, session_ms - self.engine.session_time_ms()))

    def observe(self, *observations: dict[str, Any]) -> "Trace":
        built = [
            MotionObservation(
                observation_id=o["observationId"],
                session_id=o["sessionId"],
                source_id="src-1",
                sequence=o["sequence"],
                session_time_ms=o["sessionTimeMs"],
                timestamp_ms=0,
                scope=ObservationScope(o["scope"]),
                track_id=o["trackId"],
                motion=MotionState(o["motion"]),
                quality=ObservationQuality(o["quality"]),
                zone_id=o["zoneId"],
                position=o["position"],
            )
            for o in observations
        ]
        self._record(
            {"op": "observe", "observations": list(observations)},
            lambda: self.engine.process_observations(built),
        )
        return self

    def finish(self) -> "Trace":
        self._record({"op": "finish"}, self.engine.confirm_finish)
        return self

    def stop(self) -> "Trace":
        self._record({"op": "stop"}, self.engine.stop)
        return self

    def reset(self) -> "Trace":
        self._record({"op": "reset"}, self.engine.reset)
        return self

    def configure(self, config: GameConfig) -> "Trace":
        def action() -> tuple[DomainEvent, ...]:
            self.engine.configure(config)
            return ()

        self._record({"op": "configure", "config": config_json(config)}, action)
        return self

    # --------------------------------------------------------------- observation

    def obs(
        self,
        t: int,
        motion: str = "move",
        *,
        track: str | None = None,
        zone: str | None = None,
        quality: str = "valid",
        session_id: str = SESSION_ID,
        position: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        self._obs_counter += 1
        n = self._obs_counter
        return {
            "observationId": f"obs-{n:03d}",
            "sessionId": session_id,
            "sequence": n,
            "sessionTimeMs": t,
            "scope": "person" if track is not None else "zone",
            "trackId": track,
            "motion": motion,
            "quality": quality,
            "zoneId": zone,
            "position": position,
        }

    def at(self, t: int, motion: str = "move", **kwargs: Any) -> "Trace":
        """Advance the clock to ``t`` and deliver one observation stamped ``t``."""
        return self.advance_to(t).observe(self.obs(t, motion, **kwargs))

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "clockStartMs": CLOCK_START_MS,
            "initialSessionId": "s-0",
            "config": config_json(self.config),
            "steps": self.entries,
        }


def config_json(config: GameConfig) -> dict[str, Any]:
    return config.model_dump(mode="json", by_alias=True)


# ======================================================================= hand-written cases


def hand_written() -> list[Trace]:
    traces: list[Trace] = []

    def trace(name: str, description: str, **config: Any) -> Trace:
        t = Trace(name, description, make_config(**config))
        traces.append(t)
        return t

    # --- build B -----------------------------------------------------------------------
    trace(
        "b-violation-in-red", "B: valid motion in RED ends the round with a violation"
    ).start().at(1500, "move").at(3700, "move")

    trace(
        "b-green-and-grace-allowed",
        "B: motion in GREEN and in the grace period is not a violation; the exact RED start counts",
    ).start().at(1200, "move").at(3200, "move").at(
        3500, "move"
    )  # exactly at RED start: RED applies

    t = trace(
        "b-unknown-and-uncertain-never-penalize",
        "B: STILL/UNKNOWN and low-quality MOVE in RED never penalize",
    ).start()
    t.at(3600, "still").at(3650, "unknown").at(3700, "move", quality="uncertain").at(
        3750, "move", quality="unavailable"
    )

    t = trace(
        "b-manual-finish",
        "B: the host confirms the finish only during GREEN; other phases are rejected",
    ).start()
    t.finish()  # COUNTDOWN -> INVALID_PHASE
    t.advance_to(1100).finish()

    t = trace(
        "b-manual-finish-rejected-in-red", "B: manual finish in RED is rejected and keeps the phase"
    ).start()
    t.advance_to(3600).finish().stop()

    t = trace(
        "b-failed-finish-keeps-due-events",
        "A rejected command must not lose the phase changes that were already due",
    ).start()
    t.wait(3700)  # nobody ticked: GREEN, GRACE and RED are all due
    t.finish().advance(0)

    t = trace(
        "b-timeout-wins-ties",
        "B: round timeout wins over a phase end at the same instant",
        round_timeout_ms=2000,
    ).start()
    t.advance_to(3000)

    t = trace(
        "b-source-loss-watchdog",
        "B: no decisive observation for unknownAbortMs aborts with source_unavailable",
        unknown_abort_ms=3000,
    ).start()
    t.advance_to(1000 + 2999).advance(1)

    t = trace(
        "b-watchdog-fed-by-valid-only",
        "UNKNOWN does not refresh the watchdog, STILL does",
        unknown_abort_ms=3000,
    ).start()
    t.at(2000, "unknown", quality="unavailable").at(3000, "still").advance_to(5900).advance(150)

    t = trace(
        "b-observation-filters",
        "Wrong-session, future, stale and earlier-phase observations are dropped",
        observation_max_age_ms=100,
    ).start()
    t.advance_to(4000)
    t.observe(t.obs(3950, "move", session_id="other-session"))
    t.observe(t.obs(4400, "move"))  # from the future
    t.observe(t.obs(3800, "move"))  # stale (age 200 > 100)
    t.observe(t.obs(3499, "move"))  # earlier phase
    t.observe(t.obs(3950, "move"))  # fresh and current: violation

    t = trace(
        "b-zone-with-several-players-is-anonymous",
        "B: zone motion with a multi-player roster is attributed to nobody",
        player_count=2,
    ).start(["p1", "p2"])
    t.at(3600, "move")

    t = trace(
        "b-roster-and-lifecycle",
        "Roster validation, repeated start, stop/reset semantics",
        player_count=2,
    )
    t.start(["only-one"]).start(["dup", "dup"]).start([" ", "x"]).start(["alice", "bob"])
    t.start().stop().stop().start().reset().reset().start(["alice", "bob"]).advance_to(500).reset()

    t = trace(
        "phase-chain-big-jump",
        "One tick far in the future applies every due phase at its exact start",
        unknown_abort_ms=1_000_000,
    ).start()
    t.advance(9000)

    t = trace(
        "zero-length-countdown-and-grace",
        "Zero countdown and grace chain immediately",
        countdown_ms=0,
        red_grace_ms=0,
    ).start()
    t.advance(2000)

    t = (
        trace("configure-only-in-idle", "Configuration is accepted in IDLE only")
        .configure(make_config(countdown_ms=10))
        .start()
    )
    t.configure(make_config(countdown_ms=20)).stop().configure(
        make_config(countdown_ms=30)
    ).reset().configure(make_config(countdown_ms=40))

    # --- build A -----------------------------------------------------------------------
    def a_round(name: str, description: str, players: int = 3, **config: Any) -> Trace:
        t = trace(name, description, game_mode="A", player_count=players, **config)
        t.start([f"p{i}" for i in range(1, players + 1)])
        for i in range(1, players + 1):
            t.bind(f"p{i}", f"t{i}")
        return t

    t = a_round("a-eliminate-one-and-continue", "A: only the attributed player is eliminated")
    t.at(3600, "move", track="t2", zone="playfield").at(3650, "move", track="t2", zone="playfield")

    t = a_round("a-all-eliminated", "A: the round ends with all_eliminated and no winner")
    t.advance_to(3600).observe(
        *[t.obs(3600, "move", track=f"t{i}", zone="playfield") for i in (1, 2, 3)]
    )

    t = a_round("a-first-finish-wins", "A: the first valid finish-zone entry in GREEN wins")
    t.at(1500, "move", track="t3", zone="finish")

    t = a_round("a-finish-tie-ordering", "A: simultaneous finishes order by time, then track id")
    t.advance_to(1600).observe(
        t.obs(1500, "move", track="t2", zone="finish"),
        t.obs(1400, "move", track="t3", zone="finish"),
        t.obs(1400, "move", track="t1", zone="finish"),
    )

    t = a_round(
        "a-finish-conditions", "A: finish needs a valid observation in the finish zone during GREEN"
    )
    t.at(1500, "move", track="t1", zone="playfield")
    t.at(1550, "move", track="t1", zone="finish", quality="uncertain")
    t.at(3600, "still", track="t1", zone="finish")  # RED: not a finish
    t.at(4600, "move", track="t1", zone="finish")  # GREEN again: now it is

    t = a_round("a-ignored-observations", "A: zone scope and unbound tracks never eliminate anyone")
    t.at(3600, "move", track="stranger").at(3650, "move").at(
        3700, "move", track="t1", quality="uncertain"
    )

    t = a_round("a-eliminated-cannot-win", "A: an eliminated player cannot finish later")
    t.at(3600, "move", track="t1", zone="playfield").at(4600, "move", track="t1", zone="finish")

    t = a_round("a-manual-finish-unsupported", "A: host override of the finish is not available")
    t.advance_to(1100).finish()

    t = a_round("a-bind-errors", "Track binding validation", players=2)
    t.bind("nobody", "t9").bind("p1", "t2").advance_to(100)
    t.stop().bind("p1", "t5")

    t = a_round(
        "a-timeout-without-winner", "A: timeout without a winner", players=2, round_timeout_ms=5000
    )
    t.at(2500, "still", track="t1", zone="playfield").advance_to(1000 + 5000)

    t = a_round(
        "a-positions-are-kept",
        "A: reported positions and zones are stored on the player state",
        players=2,
    )
    t.at(1500, "move", track="t1", zone="playfield", position={"x": 1.5, "y": 2.0})

    return traces


# ====================================================================== scenario files


def from_scenarios() -> list[Trace]:
    traces: list[Trace] = []
    for manifest_path in sorted(SCENARIOS.glob("*/scenario.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        records = [
            json.loads(line)
            for line in (manifest_path.parent / manifest["observationFile"])
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        config = GameConfig.model_validate(
            {"gameMode": manifest["gameMode"], **manifest.get("recommendedConfig", {})}
        )
        t = Trace(
            f"scenario-{manifest['scenarioId']}",
            f"Replay of simulation/scenarios/{manifest['scenarioId']} through the engine",
            config,
        )
        players = config.player_count
        roster = [str(i) for i in range(1, players + 1)] if config.game_mode.value == "A" else None
        t.start(roster)
        for player, track in zip(
            t.engine.get_state().players, manifest.get("trackIds", []), strict=False
        ):
            t.bind(player.player_id, track)
        for index, record in enumerate(records, start=1):
            if t.engine.current_phase.value == "finished":
                break
            t.advance_to(record["tMs"])
            t.observe(
                {
                    "observationId": f"replay-{index:03d}",
                    "sessionId": SESSION_ID,
                    "sequence": index,
                    "sessionTimeMs": record["tMs"],
                    "scope": record["scope"],
                    "trackId": record.get("trackId"),
                    "motion": record["motion"],
                    "quality": record["quality"],
                    "zoneId": record.get("zoneId"),
                    "position": record.get("position"),
                }
            )
        traces.append(t)
    return traces


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    traces = hand_written() + from_scenarios()
    names = [t.name for t in traces]
    assert len(names) == len(set(names)), "duplicate trace names"
    for stale in OUT.glob("*.json"):
        if stale.stem not in names:
            stale.unlink()
    for trace in traces:
        (OUT / f"{trace.name}.json").write_text(
            json.dumps(trace.to_json(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    print(f"Exported {len(traces)} golden traces to {OUT}")


if __name__ == "__main__":
    main()
