import pytest
from pydantic import ValidationError

from rlgl_core.contracts.api import GameSnapshot, StartGameRequest
from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.geometry import Position2D
from rlgl_core.contracts.hardware import DeviceCommand
from rlgl_core.contracts.observations import MotionObservation
from rlgl_core.contracts.websocket import event_adapter


def observation():
    return dict(
        observationId="obs-1",
        sessionId="round-1",
        sourceId="mock-1",
        sequence=1,
        sessionTimeMs=4200,
        timestampMs=1795770004200,
        scope="zone",
        motion="move",
        quality="valid",
        confidence=0.94,
    )


def test_config():
    assert GameConfig().model_dump(mode="json", by_alias=True)["redGraceMs"] == 500


@pytest.mark.parametrize(
    "kwargs", [{"green_min_ms": 8000}, {"red_min_ms": 6000}, {"countdown_ms": -1}]
)
def test_invalid_config(kwargs):
    with pytest.raises(ValidationError):
        GameConfig(**kwargs)


def test_observation():
    data = observation()
    obj = MotionObservation.model_validate(data)
    assert obj.model_dump(mode="json", by_alias=True)["observationId"] == "obs-1"


@pytest.mark.parametrize(
    "changes",
    [
        {"scope": "person"},
        {"trackId": "track-1"},
        {"confidence": 1.1},
        {"confidence": -0.1},
        {"schemaVersion": 2},
    ],
)
def test_invalid_observation(changes):
    with pytest.raises(ValidationError):
        MotionObservation.model_validate(observation() | changes)


def test_nonfinite():
    with pytest.raises(ValidationError):
        Position2D(x=float("nan"), y=0)


def test_idle_snapshot():
    assert GameSnapshot().session_id is None
    with pytest.raises(ValidationError):
        GameSnapshot(session_id="round-1")


def test_duplicate_players():
    with pytest.raises(ValidationError):
        StartGameRequest.model_validate({"players": [{"id": "p"}, {"id": "p"}]})


def test_device_payload():
    with pytest.raises(ValidationError):
        DeviceCommand(command_id="cmd-1", sequence=1, type="display.set")


def test_event_roundtrip():
    payload = dict(
        type="game.violation",
        sequence=2,
        sessionId="round-1",
        timestampMs=1795770004200,
        sessionTimeMs=4200,
        data={"observationId": "obs-1", "phase": "red"},
    )
    event = event_adapter.validate_python(payload)
    assert event_adapter.validate_json(event_adapter.dump_json(event, by_alias=True)) == event


def test_invalid_event_payload():
    with pytest.raises(ValidationError):
        event_adapter.validate_python(
            {"type": "game.violation", "sequence": 2, "timestampMs": 1, "data": {}}
        )


def test_snapshot_sequence():
    with pytest.raises(ValidationError):
        event_adapter.validate_python(
            {"type": "game.state", "sequence": 2, "timestampMs": 1, "data": {}}
        )
