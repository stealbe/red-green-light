# Validation and quality gates

The QA & Data Visualization Engineer owns test scenarios, accuracy/latency/error analysis, CSI plots and diagnostics. Software Engineer supplies interfaces, observability, API/game unit tests and integration support. RF engineer supplies algorithm outputs and calibration context. Ground truth must be independent of inference for accuracy claims.

## Test matrix

| Area | Minimum cases |
|---|---|
| Game B | start/stop/reset, random phase schedule with seed, grace boundary, red move, still, unknown, manual finish, timeout |
| Game A | 2–4 players, single elimination, repeated violation, simultaneous events, lost track, no winner, valid finish |
| Sources | calibration failure, missing data, stale/future/duplicate observation, EOF, cancellation, wrong-session data |
| Contracts | invalid enum, missing required ID, confidence outside range, nonfinite values, coordinate/time alignment |
| REST | status/OpenAPI, lifecycle, invalid config, wrong-phase 409, unsupported source, concurrent start |
| WS | initial snapshot, ordering, duplicate/gap, reconnect, slow client, disconnect during round |
| Hardware A | command mapping, ack timeout, retry dedupe, reconnect, safe disconnect |
| Frontend | state rendering, control disabled on disconnect, error handling, A/B capability visibility |
| End-to-end | host starts round, mock observes move in red, violation/result appears in web, reset works |

Use pytest for domain and API, Vitest for frontend state and protocol utilities, Playwright for end-to-end once UI exists. Do not claim tests exist until implemented. Use injected clock and seeded RNG; avoid timing-dependent sleeps in unit tests. Create fixtures around exact phase boundaries and quality flags. Keep CI deterministic without GPU, Wi-Fi hardware or cloud accounts.

## Metrics

For RF classification, report confusion matrix for MOVE/STILL/UNKNOWN (explicit abstention category), precision, recall, F1, false positives per minute of actual stillness, and coverage (valid classified windows / eligible truth windows). State window definition and matching tolerance; report unknowns separately rather than removing them from all denominators. Report detection latency using matched true events and aligned clocks (median, p95, sample count), and separate processing latency from transport and end-to-end game reaction. For A, report position error in meters (median/RMSE/p95 over matched valid tracks), missed track rate, identity switches and association policy. Also report unmatched/invalid observations, not only successfully matched ones. Game metrics: expected vs actual violations, false eliminations, missed violations, successful finish detection and reaction time. Define scenario counts and acceptance thresholds with RF/QA lead before evaluation; no fabricated target accuracy.

## Diagnostics and report contract

Each run: runId, scenarioId, sourceMode, provenance, sceneVersion, algorithmVersion, config hash or frozen config, seed, timestamp, sample counts, metric definitions/results and limitations. Keep truth, inference, raw CSI and game events distinct. Plotly dashboards show CSI summary, motion classification, timeline of phases/violations, tracking results (A), and matching/metrics. Never mix mock, synthetic RF and real-world scores in a single unlabelled aggregate.

## CI and development

Retain existing GitHub Actions for `main` and `dev`: npm ci, ESLint, Prettier, TypeScript, Vite build; uv sync --locked, Ruff lint/format and pytest. Once core is packaged, extend backend job from apps/backend to check both trees using `uv run --locked ruff check . ../../core` and `uv run --locked ruff format --check . ../../core`, plus `uv run --locked python -m pytest tests ../../core/tests` (ensure unique test module names or use importlib import mode). Mirror changes in scripts/check.ps1 and format.ps1. Define Ruff config consistently for both packages. Add frontend tests to CI only once npm scripts and tests exist. Physical/large RF runs are separate/manual. Local and CI checks must pass before dev → main.

## Stage 2 acceptance

Architecture and contracts reviewed; source and game boundaries defined; package layout agreed; open RF/3D/QA decisions recorded with owners; no conflicting requirements in docs; existing infrastructure CI remains green. Implementation of core models/interfaces and their tests may be done as a small follow-up commit within stage 2 if team wants executable skeleton. Full game logic belongs to stage 3.
