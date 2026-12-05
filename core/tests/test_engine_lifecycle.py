import pytest

from rlgl_core.contracts.enums import GamePhase, MotionState, RoundEndReason
from rlgl_core.game.events import GameReset, GameStarted, PhaseChanged, RoundFinished
from rlgl_core.game.exceptions import InvalidPhaseError, InvalidTransitionError
from rlgl_core.game.state_machine import StateMachine

GREEN_1 = 1000
GRACE_1 = 3000
RED_1 = 3500
GREEN_2 = 4500


def test_start_enters_countdown_and_emits_events(make_engine):
    engine = make_engine()
    events = engine.start()
    assert engine.current_phase == GamePhase.COUNTDOWN
    assert [type(e) for e in events] == [GameStarted, PhaseChanged]
    assert engine.get_state().phase.ends_at_session_ms == 1000


def test_start_only_from_idle(make_engine):
    engine = make_engine()
    engine.start()
    with pytest.raises(InvalidPhaseError):
        engine.start()
    engine.stop()
    with pytest.raises(InvalidPhaseError):  # FINISHED requires reset
        engine.start()


def test_phase_boundaries_are_half_open(make_engine, clock):
    engine = make_engine()
    engine.start()
    clock.advance(999)
    assert engine.tick() == ()
    assert engine.current_phase == GamePhase.COUNTDOWN
    clock.advance(1)  # exact boundary: next phase applies
    engine.tick()
    assert engine.current_phase == GamePhase.GREEN


def test_large_clock_jump_processes_every_phase_with_exact_starts(make_engine, clock):
    engine = make_engine()
    engine.start()
    clock.advance(GREEN_2 + 100)
    events = engine.tick()
    phases = [(e.phase.type, e.phase.started_at_session_ms) for e in events]
    assert phases == [
        (GamePhase.GREEN, GREEN_1),
        (GamePhase.RED_GRACE, GRACE_1),
        (GamePhase.RED, RED_1),
        (GamePhase.GREEN, GREEN_2),
    ]


def test_zero_length_countdown_and_grace(make_engine, clock):
    engine = make_engine(countdown_ms=0, red_grace_ms=0)
    engine.start()
    clock.advance(2000)
    engine.tick()
    assert engine.current_phase == GamePhase.RED  # GREEN [0,2000) -> GRACE(0) -> RED


def test_same_seed_gives_same_random_schedule(make_engine, clock):
    def schedule():
        engine = make_engine(
            green_min_ms=1000,
            green_max_ms=9000,
            red_min_ms=500,
            red_max_ms=4000,
            unknown_abort_ms=1_000_000,
            seed=42,
        )
        engine.start()
        clock.advance(60_000)
        return [
            (e.phase.type, e.phase.started_at_session_ms)
            for e in engine.tick()
            if isinstance(e, PhaseChanged)
        ]

    first = schedule()
    assert len(first) > 5
    assert first == schedule()


def test_round_timeout_starts_at_first_green(make_engine, clock):
    engine = make_engine(round_timeout_ms=10_000, unknown_abort_ms=100_000)
    engine.start()
    clock.advance(GREEN_1 + 10_000)
    events = engine.tick()
    result = engine.get_state().result
    assert result is not None
    assert result.reason == RoundEndReason.TIMEOUT
    assert result.winner_id is None
    assert result.finished_at_session_ms == GREEN_1 + 10_000
    assert isinstance(events[-1], RoundFinished)


def test_timeout_wins_over_phase_end_at_identical_deadline(make_engine, clock):
    engine = make_engine(round_timeout_ms=2000)  # first GREEN also ends at 3000
    engine.start()
    clock.advance(3000)
    engine.tick()
    assert engine.current_phase == GamePhase.FINISHED
    assert engine.get_state().result.reason == RoundEndReason.TIMEOUT


def test_stop_is_idempotent_in_idle_and_finished(make_engine):
    engine = make_engine()
    assert engine.stop() == ()
    engine.start()
    events = engine.stop()
    assert engine.get_state().result.reason == RoundEndReason.STOPPED
    assert isinstance(events[-1], RoundFinished)
    assert engine.stop() == ()


def test_stop_rejects_non_stop_reason(make_engine):
    engine = make_engine()
    engine.start()
    with pytest.raises(ValueError):
        engine.stop(RoundEndReason.WINNER)


def test_reset_while_running_aborts_then_returns_to_idle(make_engine):
    engine = make_engine()
    engine.start()
    events = engine.reset()
    assert [type(e) for e in events] == [RoundFinished, GameReset]
    assert events[0].result.reason == RoundEndReason.STOPPED
    assert engine.current_phase == GamePhase.IDLE
    assert engine.get_state().result is None


def test_reset_from_finished_allows_new_round_with_new_session_id(make_engine):
    engine = make_engine()
    engine.start()
    engine.stop()
    engine.reset()
    events = engine.start(session_id="session-2")
    assert engine.get_state().session_id == "session-2"
    assert events[0].session_id == "session-2"


def test_revision_increases_monotonically(make_engine, clock):
    engine = make_engine()
    revisions = [engine.get_state().revision]
    engine.start()
    revisions.append(engine.get_state().revision)
    clock.advance(1000)
    engine.tick()
    revisions.append(engine.get_state().revision)
    assert revisions == sorted(set(revisions))


def test_configure_only_in_idle(make_engine):
    engine = make_engine()
    engine.configure(engine.get_state().config.model_copy(update={"countdown_ms": 10}))
    engine.start()
    with pytest.raises(InvalidPhaseError):
        engine.configure(engine.get_state().config)


def test_roster_must_match_player_count(make_engine):
    engine = make_engine(player_count=2, game_mode="A")
    with pytest.raises(ValueError):
        engine.start(roster=["only-one"])
    with pytest.raises(ValueError):
        engine.start(roster=["dup", "dup"])
    engine.start(roster=["alice", "bob"])
    assert [p.player_id for p in engine.get_state().players] == ["alice", "bob"]


def test_state_machine_rejects_invalid_transition():
    with pytest.raises(InvalidTransitionError):
        StateMachine().transition(GamePhase.IDLE, GamePhase.GREEN)


def test_source_loss_aborts_after_unknown_abort_ms(make_engine, clock, make_obs):
    engine = make_engine(unknown_abort_ms=3000, round_timeout_ms=60000)
    engine.start()
    clock.advance(GREEN_1 + 2999)
    engine.tick()
    assert engine.current_phase != GamePhase.FINISHED
    clock.advance(1)
    engine.tick()
    result = engine.get_state().result
    assert result.reason == RoundEndReason.SOURCE_UNAVAILABLE
    assert result.finished_at_session_ms == GREEN_1 + 3000


def test_valid_observation_keeps_source_alive_but_unknown_does_not(make_engine, clock, make_obs):
    engine = make_engine(unknown_abort_ms=3000)
    engine.start()
    clock.advance(GREEN_1 + 2000)
    engine.tick()
    engine.process_observation(make_obs(GREEN_1 + 2000, MotionState.UNKNOWN))
    clock.advance(1000)  # 3000 since first GREEN, UNKNOWN did not refresh the watchdog
    engine.tick()
    assert engine.get_state().result.reason == RoundEndReason.SOURCE_UNAVAILABLE

    engine = make_engine(unknown_abort_ms=3000)
    clock.advance(10_000)
    engine.reset()
    engine.start()
    clock.advance(GREEN_1 + 2000)
    engine.tick()
    engine.process_observation(make_obs(GREEN_1 + 2000, MotionState.STILL))
    clock.advance(1000)
    engine.tick()
    assert engine.current_phase != GamePhase.FINISHED


def test_no_source_abort_during_countdown(make_engine, clock):
    engine = make_engine(countdown_ms=20_000, unknown_abort_ms=1000)
    engine.start()
    clock.advance(19_000)
    engine.tick()
    assert engine.current_phase == GamePhase.COUNTDOWN
