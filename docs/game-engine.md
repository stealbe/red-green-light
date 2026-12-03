# Game engine

## 1. Responsibilities

Pure domain logic: phases, timing, participant state, violations, finish and round result. It receives normalized observations and commands, never raw CSI or scene transforms. A/B share the same engine with capability-dependent rules.

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> COUNTDOWN: start after readiness
  COUNTDOWN --> GREEN: countdown elapsed
  GREEN --> RED_GRACE: green elapsed
  RED_GRACE --> RED: grace elapsed
  RED --> GREEN: red elapsed
  GREEN --> FINISHED: finish condition
  RED --> FINISHED: all eliminated / timeout
  RED_GRACE --> FINISHED: timeout
  COUNTDOWN --> FINISHED: stop / source failure
  GREEN --> FINISHED: stop / source failure
  RED_GRACE --> FINISHED: stop / source failure
  RED --> FINISHED: stop / source failure
  FINISHED --> IDLE: reset
```

Calibration is a separate source readiness state, not a game phase. Reset is also allowed while running and atomically aborts the old session before returning IDLE. Start creates a new session ID only from IDLE; FINISHED requires reset. Stop is idempotent in IDLE/FINISHED. VIOLATION is an event, not a phase.

## 2. Proposed configuration

| Field (wire) | Type / suggested default | Constraints |
|---|---|---|
| gameMode | B | A or B |
| sourceMode | mock | see simulation.md |
| countdownMs | 3000 | integer >=0 |
| greenMinMs / greenMaxMs | 3000 / 7000 | positive, min <= max |
| redMinMs / redMaxMs | 2000 / 5000 | positive, min <= max; RED duration excludes grace |
| redGraceMs | 500 | >=0 |
| roundTimeoutMs | 60000 | >0, starts at first GREEN |
| observationMaxAgeMs | 1000 | >0; tune to detector latency |
| unknownAbortMs | 5000 | >0; proposed source-wide loss threshold; measured from the last decisive observation, armed at first GREEN |
| playerCount | 1 | 1–4; mode A requires 2–4 |
| finishZoneId | "finish" | zone ID that counts as the finish line in A |
| seed | null | integer or null; for reproducible random schedule |

These are initial engineering defaults, not agreed game-design values. Freeze config for each round. The engine receives an injected clock and seeded RNG. No real sleeps in domain tests. Half-open intervals `[phaseStart, phaseEnd)`; at an exact boundary the next phase applies. Deadline ordering: process due phase transitions before observations with equal event time. Timeout wins over finish at an identical deadline. Coordinator rejects stale, duplicate, future or wrong-session observations; a late observation does not retroactively eliminate a player after the phase has changed. Define a supported lateness budget with RF lead before claiming timing accuracy.

## 3. Rules

| Condition | Behavior |
|---|---|
| MOVE in GREEN | allowed |
| MOVE in RED_GRACE | no violation |
| MOVE in RED, valid attributable observation | violation |
| STILL | no violation |
| UNKNOWN, low quality or missing observation | no violation; expose uncertainty |
| Duplicate violation for eliminated player | ignore |
| Source unavailable or prolonged source-wide UNKNOWN | abort with `source_unavailable` rather than fake a winner |

B supports one participant or anonymous zone motion. Zone motion has no invented identity. Proposed B rule: first confirmed RED violation ends round as `violation`; host may confirm finish only during GREEN. A: violation eliminates only the attributed active player; other players continue. If identity is uncertain, emit diagnostic UNKNOWN rather than eliminating anyone. Proposed A finish: first valid tracked finish-zone entry during GREEN wins; use deterministic ordering by observation time, then track ID for ties until team decides tie policy. All eliminated ends with no winner. On timeout no winner unless a winner was already recorded. A must not claim a detected finish if tracking is unavailable; host override is not assumed for A. Tracking IDs are session-local, not personal identities.

## 4. Domain objects

`GameConfig`, `GameSession`, `GamePhase`, `GameMode`, `PlayerState`, `PlayerStatus`, `MotionState`, `RoundResult`, `GameEvent`. Player status: active/eliminated/finished; tracking quality is separate. A session has phase, phase deadline, round deadline, participants, result and revision. B zone sessions may have an empty player list. Stop produces reason `stopped`, reset clears the prior snapshot, and history can retain old events for diagnostics.

Implemented interface (`rlgl_core.game.engine.GameEngine`, time from the injected clock): `configure(config)` (IDLE only), `start(roster, session_id)`, `tick()`, `process_observation(s)`, `confirm_finish()` (B, GREEN only), `bind_track(player_id, track_id)` (A, association policy stays with the coordinator), `stop(reason)`, `reset()`, `get_state()`. Each mutation returns domain events (`game/events.py`); the coordinator wraps them into wire envelopes and publishes after successful commit. Events produced before an exception (e.g. phase changes processed before a rejected `confirm_finish`) are kept and returned by the next call. A/B differences live in `game/rules/` (`ModeARules`, `ModeBRules`). `process_observations` orders a batch by session time, then track ID, then observation ID. The engine drops wrong-session, future, stale (> observationMaxAgeMs) and earlier-phase observations; duplicate/sequence filtering stays with the coordinator. No network calls inside engine. Detailed wire fields in data-contracts.md and api.md.
