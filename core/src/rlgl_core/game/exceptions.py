class GameError(Exception):
    """Base class for domain errors raised by the game engine."""


class InvalidTransitionError(GameError, ValueError):
    """The requested phase transition is not part of the state machine."""


class InvalidPhaseError(GameError):
    """The operation is not allowed in the current phase (REST: 409)."""


class UnsupportedOperationError(GameError):
    """The operation is not supported by the configured game mode."""


class InvalidRosterError(GameError, ValueError):
    """The roster or track binding is inconsistent with the game configuration."""
