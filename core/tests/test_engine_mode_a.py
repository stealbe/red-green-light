import pytest
from pydantic import ValidationError

from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import (
    GameMode,
    GamePhase,
    MotionState,
    ObservationQuality,
    PlayerStatus,
    RoundEndReason,
)
from rlgl_core.game.events import ViolationDetected
from rlgl_core.game.exceptions import (
    InvalidPhaseError,
    InvalidRosterError,
    UnsupportedOperationError,
)

GREEN_1 = 1000
RED_1 = 3500
GREEN_2 = 4500


def run_to(engine, clock, session_ms: int) -> None:
    clock.advance(session_ms - (clock.now_ms() - engine.get_state().started_at_ms))
    engine.tick()


@pytest.fixture
def engine_a(make_engine):
    engine = make_engine(game_mode=GameMode.A, player_count=3)
    engine.start(roster=["p1", "p2", "p3"])
    engine.bind_track("p1", "t1")
    engine.bind_track("p2", "t2")
    engine.bind_track("p3", "t3")
    return engine


def status(engine):
    return {p.player_id: p.status for p in engine.get_state().players}


def test_config_a_requires_two_to_four_players():
    with pytest.raises(ValidationError):
        GameConfig(game_mode=GameMode.A, player_count=1)
    with pytest.raises(ValidationError):
        GameConfig(game_mode=GameMode.A, player_count=5)
    assert GameConfig(game_mode=GameMode.A, player_count=4).player_count == 4


def test_violation_eliminates_only_attributed_player(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    events = engine_a.process_observation(make_obs(RED_1 + 100, track="t2"))
    assert status(engine_a) == {
        "p1": PlayerStatus.ACTIVE,
        "p2": PlayerStatus.ELIMINATED,
        "p3": PlayerStatus.ACTIVE,
    }
    assert engine_a.current_phase == GamePhase.RED
    violation = next(e for e in events if isinstance(e, ViolationDetected))
    assert violation.player_id == "p2"


def test_duplicate_violation_for_eliminated_player_is_ignored(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observation(make_obs(RED_1 + 100, track="t2"))
    events = engine_a.process_observation(make_obs(RED_1 + 100, track="t2"))
    assert not any(isinstance(e, ViolationDetected) for e in events)


def test_all_eliminated_ends_round_without_winner(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observations([make_obs(RED_1 + 100, track=t) for t in ("t1", "t2", "t3")])
    result = engine_a.get_state().result
    assert result.reason == RoundEndReason.ALL_ELIMINATED
    assert result.winner_id is None


def test_unbound_track_and_zone_scope_never_eliminate(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observation(make_obs(RED_1 + 100, track="stranger"))
    engine_a.process_observation(make_obs(RED_1 + 100))  # zone scope: not decisive in A
    assert all(s == PlayerStatus.ACTIVE for s in status(engine_a).values())


def test_uncertain_move_does_not_eliminate(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observation(
        make_obs(RED_1 + 100, track="t1", quality=ObservationQuality.UNCERTAIN)
    )
    assert status(engine_a)["p1"] == PlayerStatus.ACTIVE


def test_first_valid_finish_in_green_wins(engine_a, clock, make_obs):
    run_to(engine_a, clock, GREEN_1 + 500)
    engine_a.process_observation(
        make_obs(GREEN_1 + 500, MotionState.MOVE, track="t3", zone="finish")
    )
    state = engine_a.get_state()
    assert state.result.reason == RoundEndReason.WINNER
    assert state.result.winner_id == "p3"
    assert status(engine_a)["p3"] == PlayerStatus.FINISHED


def test_finish_requires_valid_quality_and_finish_zone_and_green(engine_a, clock, make_obs):
    run_to(engine_a, clock, GREEN_1 + 500)
    engine_a.process_observation(make_obs(GREEN_1 + 500, track="t1", zone="playfield"))
    engine_a.process_observation(
        make_obs(GREEN_1 + 500, track="t1", zone="finish", quality=ObservationQuality.UNCERTAIN)
    )
    assert engine_a.current_phase == GamePhase.GREEN
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observation(
        make_obs(RED_1 + 100, MotionState.STILL, track="t1", zone="finish")
    )
    assert engine_a.current_phase == GamePhase.RED


def test_simultaneous_finish_is_ordered_by_time_then_track_id(engine_a, clock, make_obs):
    run_to(engine_a, clock, GREEN_1 + 600)
    batch = [
        make_obs(GREEN_1 + 500, track="t2", zone="finish"),
        make_obs(GREEN_1 + 400, track="t3", zone="finish"),
        make_obs(GREEN_1 + 400, track="t1", zone="finish"),
    ]
    engine_a.process_observations(batch)
    assert engine_a.get_state().result.winner_id == "p1"  # earliest time, then smallest track id


def test_eliminated_player_cannot_win(engine_a, clock, make_obs):
    run_to(engine_a, clock, RED_1 + 100)
    engine_a.process_observation(make_obs(RED_1 + 100, track="t1"))
    run_to(engine_a, clock, GREEN_2 + 100)
    engine_a.process_observation(make_obs(GREEN_2 + 100, track="t1", zone="finish"))
    assert engine_a.current_phase == GamePhase.GREEN


def test_manual_finish_unsupported_in_a(engine_a):
    with pytest.raises(UnsupportedOperationError):
        engine_a.confirm_finish()


def test_bind_track_validation(engine_a, make_engine):
    with pytest.raises(InvalidRosterError):
        engine_a.bind_track("nobody", "t9")
    with pytest.raises(InvalidRosterError):
        engine_a.bind_track("p1", "t2")  # already bound to p2
    idle = make_engine(game_mode=GameMode.A, player_count=2)
    with pytest.raises(InvalidPhaseError):
        idle.bind_track("1", "t1")


def test_timeout_without_winner(make_engine, clock, make_obs):
    engine = make_engine(game_mode=GameMode.A, player_count=2, round_timeout_ms=5000)
    engine.start()
    engine.bind_track("1", "t1")
    run_to(engine, clock, GREEN_1 + 2500)
    engine.process_observation(make_obs(GREEN_1 + 2500, MotionState.STILL, track="t1"))
    run_to(engine, clock, GREEN_1 + 5000)
    result = engine.get_state().result
    assert result.reason == RoundEndReason.TIMEOUT
    assert result.winner_id is None
