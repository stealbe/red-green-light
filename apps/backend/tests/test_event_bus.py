import pytest
from pydantic import ValidationError
from rlgl_core.contracts.api import GameSnapshot
from rlgl_core.contracts.events import SystemErrorData

from services.event_bus import EventBus


def error_data(code: str = "x") -> SystemErrorData:
    return SystemErrorData(code=code, message="m", recoverable=True)


def test_sequence_is_strictly_increasing_and_envelope_is_camel_case():
    bus = EventBus(time_ms=lambda: 123)
    first = bus.publish("system.error", error_data())
    second = bus.publish("system.error", error_data())
    assert (first["sequence"], second["sequence"]) == (1, 2)
    assert bus.last_sequence == 2
    assert first["schemaVersion"] == 1
    assert first["timestampMs"] == 123
    assert first["sessionId"] is None and first["sessionTimeMs"] is None
    assert first["data"] == {"code": "x", "message": "m", "recoverable": True}


def test_make_data_receives_the_assigned_sequence():
    bus = EventBus()
    bus.publish("system.error", error_data())
    wire = bus.publish("game.state", make_data=lambda seq: GameSnapshot(last_event_sequence=seq))
    assert wire["sequence"] == wire["data"]["lastEventSequence"] == 2


def test_invalid_event_does_not_advance_the_sequence():
    bus = EventBus()
    with pytest.raises(ValidationError):
        bus.publish("game.state", GameSnapshot(last_event_sequence=99))  # sequence mismatch
    assert bus.last_sequence == 0


def test_subscribers_receive_only_events_after_subscribing_and_can_unsubscribe():
    bus = EventBus()
    bus.publish("system.error", error_data("before"))
    subscriber = bus.subscribe()
    bus.publish("system.error", error_data("after"))
    assert [m["data"]["code"] for m in _drain(subscriber)] == ["after"]
    bus.unsubscribe(subscriber)
    bus.publish("system.error", error_data("later"))
    assert subscriber.queue.empty()
    assert bus.subscriber_count == 0


def test_slow_subscriber_is_dropped_without_affecting_others():
    bus = EventBus(queue_size=2)
    slow, healthy = bus.subscribe(), bus.subscribe()
    for _ in range(2):
        bus.publish("system.error", error_data())
    _drain(healthy)
    bus.publish("system.error", error_data())  # slow queue is full -> overflow
    assert slow.overflowed
    assert _drain(slow) == [None]  # sentinel only: the client must reconnect and resync
    assert not healthy.overflowed
    assert len(_drain(healthy)) == 1
    bus.publish("system.error", error_data())
    assert _drain(slow) == []  # nothing more is delivered to an overflowed subscriber


def _drain(subscriber):
    items = []
    while not subscriber.queue.empty():
        items.append(subscriber.queue.get_nowait())
    return items
