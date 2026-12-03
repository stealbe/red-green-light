import pytest

from rlgl_core.contracts.enums import (
    GamePhase,
    MotionState,
    ObservationQuality,
    PlayerStatus,
    RoundEndReason,
)
from rlgl_core.game.events import RoundFinished, ViolationDetected
from rlgl_core.game.exceptions import InvalidPhaseError

GREEN_1 = 1000
GRACE_1 = 3000
RED_1 = 3500


def run_to(engine, clock, session_ms: int) -> None:
    clock.advance(session_ms - (clock.now_ms() - engine.get_state().started_at_ms))
    engine.tick()


@pytest.fixture
def engine_b(make_engine):
    engine = make_engine()
    engine.start()
    return engine


def test_move_in_green_is_allowed(engine_b, clock, make_obs):
    run_to(engine_b, clock, GREEN_1 + 500)
    events = engine_b.process_observation(make_obs(GREEN_1 + 500))
    assert not any(isinstance(e, ViolationDetected) for e in events)
    assert engine_b.current_phase == GamePhase.GREEN


def test_move_in_red_grace_is_not_a_violation(engine_b, clock, make_obs):
    run_to(engine_b, clock, GRACE_1 + 100)
    engine_b.process_observation(make_obs(GRACE_1 + 100))
    assert engine_b.current_phase == GamePhase.RED_GRACE


def test_valid_move_in_red_ends_round_with_violation(engine_b, clock, make_obs):
    run_to(engine_b, clock, RED_1 + 200)
    events = engine_b.process_observation(make_obs(RED_1 + 200))
    state = engine_b.get_state()
    assert state.phase.type == GamePhase.FINISHED
    assert state.result.reason == RoundEndReason.VIOLATION
    assert state.result.winner_id is None
    assert state.result.finished_at_session_ms == RED_1 + 200
    assert state.players[0].status == PlayerStatus.ELIMINATED
    violation = next(e for e in events if isinstance(e, ViolationDetected))
    assert violation.player_id == "1"
    assert isinstance(events[-1], RoundFinished)


def test_exact_red_start_counts_as_red(engine_b, clock, make_obs):
    run_to(engine_b, clock, RED_1)  # boundary: RED applies at exactly RED_1
    engine_b.process_observation(make_obs(RED_1))
    assert engine_b.get_state().result.reason == RoundEndReason.VIOLATION


@pytest.mark.parametrize(
    ("motion", "quality"),
    [
        (MotionState.STILL, ObservationQuality.VALID),
        (MotionState.UNKNOWN, ObservationQuality.VALID),
        (MotionState.MOVE, ObservationQuality.UNCERTAIN),
        (MotionState.MOVE, ObservationQuality.UNAVAILABLE),
    ],
)
def test_still_unknown_and_low_quality_never_penalize(engine_b, clock, make_obs, motion, quality):
    run_to(engine_b, clock, RED_1 + 100)
    engine_b.process_observation(make_obs(RED_1 + 100, motion, quality=quality))
    assert engine_b.current_phase == GamePhase.RED
    assert engine_b.get_state().players[0].status == PlayerStatus.ACTIVE


def test_late_observation_does_not_retroactively_eliminate(engine_b, clock, make_obs):
    obs = make_obs(RED_1 + 900)  # RED lasts until 4500
    run_to(engine_b, clock, RED_1 + 1000)  # already GREEN again when it arrives
    assert engine_b.current_phase == GamePhase.GREEN
    engine_b.process_observation(obs)
    assert engine_b.current_phase == GamePhase.GREEN


def test_observation_filters(make_engine, clock, make_obs):
    engine = make_engine(observation_max_age_ms=100)
    engine.start()
    run_to(engine, clock, RED_1 + 500)
    engine.process_observation(make_obs(RED_1 + 450, session_id="other-session"))  # wrong session
    engine.process_observation(make_obs(RED_1 + 900))  # from the future
    engine.process_observation(make_obs(RED_1 + 300))  # stale (age 200 > 100)
    engine.process_observation(make_obs(RED_1 - 1))  # belongs to the previous phase
    assert engine.current_phase == GamePhase.RED
    engine.process_observation(make_obs(RED_1 + 450))  # fresh, current phase
    assert engine.current_phase == GamePhase.FINISHED


def test_observations_ignored_outside_running_phases(make_engine, make_obs):
    engine = make_engine()
    assert engine.process_observation(make_obs(0)) == ()
    engine.start()
    engine.stop()
    assert engine.process_observation(make_obs(0)) == ()


def test_manual_finish_in_green_wins(engine_b, clock):
    run_to(engine_b, clock, GREEN_1 + 100)
    engine_b.confirm_finish()
    state = engine_b.get_state()
    assert state.result.reason == RoundEndReason.WINNER
    assert state.result.winner_id == "1"
    assert state.players[0].status == PlayerStatus.FINISHED


def test_manual_finish_rejected_outside_green(engine_b, clock):
    with pytest.raises(InvalidPhaseError):  # COUNTDOWN
        engine_b.confirm_finish()
    run_to(engine_b, clock, RED_1 + 100)
    with pytest.raises(InvalidPhaseError):
        engine_b.confirm_finish()
    assert engine_b.current_phase == GamePhase.RED


def test_failed_confirm_does_not_lose_due_phase_events(engine_b, clock):
    clock.advance(RED_1 + 100)  # nobody ticked
    with pytest.raises(InvalidPhaseError):
        engine_b.confirm_finish()
    drained = engine_b.tick()
    assert [e.phase.type for e in drained] == [
        GamePhase.GREEN,
        GamePhase.RED_GRACE,
        GamePhase.RED,
    ]


def test_zone_motion_with_several_players_is_anonymous(make_engine, clock, make_obs):
    engine = make_engine(player_count=2)
    engine.start()
    run_to(engine, clock, RED_1 + 100)
    events = engine.process_observation(make_obs(RED_1 + 100))
    violation = next(e for e in events if isinstance(e, ViolationDetected))
    assert violation.player_id is None
    assert engine.get_state().result.reason == RoundEndReason.VIOLATION
    assert all(p.status == PlayerStatus.ACTIVE for p in engine.get_state().players)


def test_player_telemetry_follows_observations(engine_b, clock, make_obs):
    run_to(engine_b, clock, GREEN_1 + 100)
    engine_b.process_observation(make_obs(GREEN_1 + 100, MotionState.STILL))
    player = engine_b.get_state().players[0]
    assert player.motion == MotionState.STILL
    assert player.quality == ObservationQuality.VALID
