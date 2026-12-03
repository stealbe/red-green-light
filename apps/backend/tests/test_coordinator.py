import pytest
from rlgl_core.contracts.api import SourceSelection
from rlgl_core.contracts.enums import (
    GameMode,
    GamePhase,
    MotionState,
    PlayerStatus,
    RoundEndReason,
    SourceMode,
    SourceStatus,
)

from services.errors import AppError

GREEN_1 = 1000
RED_1 = 3500


async def advance_to(coordinator, clock, session_ms: int) -> None:
    clock.advance(session_ms - coordinator.engine.session_time_ms())
    await coordinator.tick()


@pytest.mark.asyncio
async def test_start_requires_a_ready_source(make_coordinator):
    coordinator = make_coordinator()  # startup() not called: source unconfigured
    with pytest.raises(AppError) as error:
        await coordinator.start_game()
    assert (error.value.status, error.value.code) == (409, "SOURCE_NOT_READY")


@pytest.mark.asyncio
async def test_startup_opens_a_ready_mock_source(coord):
    status = coord.source_status()
    assert status.state == SourceStatus.READY
    assert status.mode == SourceMode.MOCK
    assert status.capabilities.supports_zone_motion


@pytest.mark.asyncio
async def test_start_publishes_started_then_state(coord, drain, types):
    subscriber = coord.bus.subscribe()
    snapshot = await coord.start_game()
    events = drain(subscriber)
    assert types(events) == ["game.started", "game.state"]
    assert snapshot.phase == GamePhase.COUNTDOWN
    assert snapshot.last_event_sequence == events[-1]["sequence"] == coord.bus.last_sequence
    assert events[0]["sessionId"] == snapshot.session_id
    assert events[0]["data"]["config"]["playerCount"] == 1


@pytest.mark.asyncio
async def test_repeated_start_is_409(coord):
    await coord.start_game()
    with pytest.raises(AppError) as error:
        await coord.start_game()
    assert (error.value.status, error.value.code) == (409, "INVALID_PHASE")


@pytest.mark.asyncio
async def test_ticks_advance_phases_and_publish_state(coord, clock, drain, types):
    await coord.start_game()
    subscriber = coord.bus.subscribe()
    await advance_to(coord, clock, GREEN_1)
    assert coord.snapshot().phase == GamePhase.GREEN
    assert types(drain(subscriber)) == ["game.state"]
    await coord.tick()  # nothing due: nothing published
    assert drain(subscriber) == []


@pytest.mark.asyncio
async def test_red_violation_flow_is_published_in_causal_order(
    coord, clock, make_obs, drain, types
):
    await coord.start_game()
    await advance_to(coord, clock, RED_1 + 100)
    subscriber = coord.bus.subscribe()
    await coord.ingest(make_obs(coord, MotionState.MOVE))
    events = drain(subscriber)
    assert types(events) == [
        "detection.result",
        "player.updated",
        "game.violation",
        "player.updated",
        "game.finished",
        "game.state",
    ]
    assert events[2]["data"]["playerId"] == "1"
    assert events[4]["data"]["reason"] == "violation"
    sequences = [e["sequence"] for e in events]
    assert sequences == list(range(sequences[0], sequences[0] + len(sequences)))
    snapshot = coord.snapshot()
    assert snapshot.phase == GamePhase.FINISHED
    assert snapshot.result.reason == RoundEndReason.VIOLATION


@pytest.mark.asyncio
async def test_duplicate_and_out_of_order_sequences_are_dropped(coord, clock, make_obs):
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 100)
    await coord.ingest(make_obs(coord, MotionState.MOVE, sequence=5))
    assert coord.players()[0].motion == MotionState.MOVE
    await coord.ingest(make_obs(coord, MotionState.STILL, sequence=5))  # duplicate
    await coord.ingest(make_obs(coord, MotionState.STILL, sequence=4))  # older
    assert coord.players()[0].motion == MotionState.MOVE
    await coord.ingest(make_obs(coord, MotionState.STILL, sequence=6))
    assert coord.players()[0].motion == MotionState.STILL


@pytest.mark.asyncio
async def test_sequence_filter_is_per_source(coord, clock, make_obs):
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 100)
    await coord.ingest(make_obs(coord, MotionState.MOVE, sequence=5, source_id="a"))
    await coord.ingest(make_obs(coord, MotionState.STILL, sequence=1, source_id="b"))
    assert coord.players()[0].motion == MotionState.STILL


@pytest.mark.asyncio
async def test_observation_from_a_closed_generation_is_ignored(coord, clock, make_obs):
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 100)
    await coord.ingest(make_obs(coord, MotionState.MOVE), generation=999)
    assert coord.players()[0].motion == MotionState.UNKNOWN


@pytest.mark.asyncio
async def test_observations_outside_a_round_are_ignored(coord, make_obs, drain):
    subscriber = coord.bus.subscribe()
    await coord.ingest(make_obs(coord, MotionState.MOVE))
    assert drain(subscriber) == []


@pytest.mark.asyncio
async def test_detection_results_are_sampled(coord, clock, make_obs, drain, types):
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 100)
    subscriber = coord.bus.subscribe()
    base = coord.engine.session_time_ms()
    for offset in (0, 50, 100, 250):  # detection_interval_ms is 200
        await coord.ingest(make_obs(coord, MotionState.STILL, time_ms=base - 250 + offset + 0))
    assert types(drain(subscriber)).count("detection.result") == 2


@pytest.mark.asyncio
async def test_detection_sampling_is_per_track(coord, clock, make_obs, drain, types):
    await coord.set_config(
        coord.config().model_copy(update={"game_mode": GameMode.A, "player_count": 2})
    )
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 300)
    subscriber = coord.bus.subscribe()
    base = coord.engine.session_time_ms()
    for track in ("track-1", "track-2"):  # same instant, different lanes
        await coord.ingest(make_obs(coord, MotionState.STILL, track=track, time_ms=base))
    await coord.ingest(make_obs(coord, MotionState.MOVE, track="track-1", time_ms=base))  # <200 ms
    published = [e for e in drain(subscriber) if e["type"] == "detection.result"]
    assert sorted(e["data"]["trackId"] for e in published) == ["track-1", "track-2"]


@pytest.mark.asyncio
async def test_b_manual_finish_only_in_green(coord, clock):
    await coord.start_game()
    with pytest.raises(AppError) as error:
        await coord.finish_game()
    assert (error.value.status, error.value.code) == (409, "INVALID_PHASE")
    await advance_to(coord, clock, GREEN_1 + 100)
    snapshot = await coord.finish_game()
    assert snapshot.result.reason == RoundEndReason.WINNER
    assert snapshot.result.winner_id == "1"


@pytest.mark.asyncio
async def test_stop_and_reset_are_safe_to_repeat_and_sequence_never_resets(coord, drain, types):
    await coord.start_game()
    subscriber = coord.bus.subscribe()
    await coord.stop_game()
    assert types(drain(subscriber)) == ["game.finished", "game.state"]
    await coord.stop_game()  # idempotent
    assert drain(subscriber) == []
    before = coord.bus.last_sequence
    snapshot = await coord.reset_game()
    assert snapshot.phase == GamePhase.IDLE and snapshot.session_id is None
    assert coord.bus.last_sequence > before
    assert types(drain(subscriber)) == ["game.state"]
    await coord.reset_game()
    new_round = await coord.start_game()
    assert new_round.phase == GamePhase.COUNTDOWN


@pytest.mark.asyncio
async def test_each_round_gets_a_new_session_id(coord):
    first = (await coord.start_game()).session_id
    await coord.reset_game()
    assert (await coord.start_game()).session_id != first


@pytest.mark.asyncio
async def test_source_loss_watchdog_ends_the_round_via_tick(coord, clock, drain, types):
    await coord.start_game()
    subscriber = coord.bus.subscribe()
    await advance_to(coord, clock, GREEN_1 + 5000)
    snapshot = coord.snapshot()
    assert snapshot.result.reason == RoundEndReason.SOURCE_UNAVAILABLE
    assert "game.finished" in types(drain(subscriber))


@pytest.mark.asyncio
async def test_failed_source_stops_the_round_and_reports_error(coord, clock, drain, types):
    await coord.start_game()
    subscriber = coord.bus.subscribe()
    await coord._source_lost(coord._generation, "boom")
    assert types(drain(subscriber)) == [
        "source.updated",
        "system.error",
        "game.finished",
        "game.state",
    ]
    assert coord.snapshot().result.reason == RoundEndReason.SOURCE_UNAVAILABLE
    assert coord.source_status().state == SourceStatus.ERROR
    assert coord.heartbeat()["data"]["health"] == "degraded"


@pytest.mark.asyncio
async def test_stale_source_lost_report_is_ignored(coord):
    await coord.start_game()
    await coord._source_lost(coord._generation - 1, "old source")
    assert coord.snapshot().phase == GamePhase.COUNTDOWN


@pytest.mark.asyncio
async def test_config_changes_only_in_idle_and_not_the_source_mode(coord):
    config = coord.config().model_copy(update={"countdown_ms": 10})
    await coord.set_config(config)
    assert coord.config().countdown_ms == 10
    with pytest.raises(AppError) as mismatch:
        await coord.set_config(config.model_copy(update={"source_mode": SourceMode.REPLAY}))
    assert (mismatch.value.status, mismatch.value.code) == (400, "SOURCE_MODE_MISMATCH")
    await coord.start_game()
    with pytest.raises(AppError) as running:
        await coord.set_config(config)
    assert (running.value.status, running.value.code) == (409, "INVALID_PHASE")


@pytest.mark.asyncio
async def test_source_selection_rules(coord):
    with pytest.raises(AppError) as unsupported:
        await coord.select_source(SourceSelection(mode=SourceMode.PHYSICAL))
    assert (unsupported.value.status, unsupported.value.code) == (409, "UNSUPPORTED_SOURCE")
    with pytest.raises(AppError) as no_dataset:
        await coord.select_source(SourceSelection(mode=SourceMode.REPLAY, dataset_id="nope"))
    assert (no_dataset.value.status, no_dataset.value.code) == (404, "UNKNOWN_DATASET")
    with pytest.raises(AppError) as unknown:
        await coord.select_source(SourceSelection(mode=SourceMode.MOCK, scenario_id="nope"))
    assert (unknown.value.status, unknown.value.code) == (404, "UNKNOWN_SCENARIO")
    status = await coord.select_source(SourceSelection(mode=SourceMode.MOCK, scenario_id="move"))
    assert status.state == SourceStatus.READY and "move" in (status.message or "")
    await coord.start_game()
    with pytest.raises(AppError) as running:
        await coord.select_source(SourceSelection(mode=SourceMode.MOCK))
    assert running.value.status == 409


@pytest.mark.asyncio
async def test_calibrate_returns_to_ready_and_is_refused_during_a_round(coord):
    assert (await coord.calibrate_source()).state == SourceStatus.READY
    await coord.start_game()
    with pytest.raises(AppError) as error:
        await coord.calibrate_source()
    assert error.value.status == 409


@pytest.mark.asyncio
async def test_roster_defines_the_player_count_in_b(coord):
    snapshot = await coord.start_game(["alice", "bob"])
    assert [p.player_id for p in snapshot.players] == ["alice", "bob"]
    assert coord.config().player_count == 2


@pytest.mark.asyncio
async def test_invalid_roster_is_400(coord):
    await coord.set_config(
        coord.config().model_copy(update={"game_mode": GameMode.A, "player_count": 2})
    )
    with pytest.raises(AppError) as too_small:
        await coord.start_game(["solo"])
    assert (too_small.value.status, too_small.value.code) == (400, "INVALID_ROSTER")
    with pytest.raises(AppError) as duplicates:
        await coord.start_game(["x", "x"])
    assert duplicates.value.code == "INVALID_ROSTER"
    assert coord.snapshot().phase == GamePhase.IDLE


@pytest.mark.asyncio
async def test_a_binds_mock_tracks_and_eliminates_only_the_violator(coord, clock, make_obs):
    await coord.set_config(
        coord.config().model_copy(update={"game_mode": GameMode.A, "player_count": 3})
    )
    await coord.start_game(["p1", "p2", "p3"])
    assert [p.track_id for p in coord.players()] == ["track-1", "track-2", "track-3"]
    await advance_to(coord, clock, RED_1 + 100)
    await coord.ingest(make_obs(coord, MotionState.MOVE, track="track-2"))
    statuses = {p.player_id: p.status for p in coord.players()}
    assert statuses == {
        "p1": PlayerStatus.ACTIVE,
        "p2": PlayerStatus.ELIMINATED,
        "p3": PlayerStatus.ACTIVE,
    }
    assert coord.snapshot().phase == GamePhase.RED


@pytest.mark.asyncio
async def test_a_finish_wins_and_manual_finish_is_unsupported(coord, clock, make_obs):
    await coord.set_config(
        coord.config().model_copy(update={"game_mode": GameMode.A, "player_count": 2})
    )
    await coord.start_game()
    await advance_to(coord, clock, GREEN_1 + 100)
    with pytest.raises(AppError) as manual:
        await coord.finish_game()
    assert (manual.value.status, manual.value.code) == (409, "UNSUPPORTED_OPERATION")
    await coord.ingest(make_obs(coord, MotionState.STILL, track="track-2", zone="finish"))
    result = coord.snapshot().result
    assert (result.reason, result.winner_id) == (RoundEndReason.WINNER, "2")


@pytest.mark.asyncio
async def test_new_subscription_gets_a_snapshot_consistent_with_the_stream(coord, drain):
    await coord.start_game()
    subscriber, snapshot = coord.open_subscription()
    assert snapshot["type"] == "system.snapshot"
    assert snapshot["sequence"] == snapshot["data"]["game"]["lastEventSequence"]
    assert snapshot["data"]["source"]["state"] == "ready"
    await coord.stop_game()
    later = drain(subscriber)
    assert later and all(e["sequence"] > snapshot["sequence"] for e in later)
    heartbeat = coord.heartbeat()
    assert heartbeat["sequence"] == heartbeat["data"]["latestSequence"] == coord.bus.last_sequence
    assert coord.bus.last_sequence == later[-1]["sequence"]  # heartbeat did not advance it
