from enum import StrEnum


class GameMode(StrEnum):
    A = "A"
    B = "B"


class SourceMode(StrEnum):
    MOCK = "mock"
    SIMULATION = "simulation"
    REPLAY = "replay"
    PHYSICAL = "physical"


class GamePhase(StrEnum):
    IDLE = "idle"
    COUNTDOWN = "countdown"
    GREEN = "green"
    RED_GRACE = "red_grace"
    RED = "red"
    FINISHED = "finished"


class MotionState(StrEnum):
    MOVE = "move"
    STILL = "still"
    UNKNOWN = "unknown"


class PlayerStatus(StrEnum):
    ACTIVE = "active"
    ELIMINATED = "eliminated"
    FINISHED = "finished"


class ObservationScope(StrEnum):
    ZONE = "zone"
    PERSON = "person"


class ObservationQuality(StrEnum):
    VALID = "valid"
    UNCERTAIN = "uncertain"
    UNAVAILABLE = "unavailable"


class SourceStatus(StrEnum):
    UNCONFIGURED = "unconfigured"
    LOADING = "loading"
    CALIBRATING = "calibrating"
    READY = "ready"
    ERROR = "error"


class RoundEndReason(StrEnum):
    WINNER = "winner"
    VIOLATION = "violation"
    ALL_ELIMINATED = "all_eliminated"
    TIMEOUT = "timeout"
    STOPPED = "stopped"
    SOURCE_UNAVAILABLE = "source_unavailable"
