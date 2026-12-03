from pydantic import JsonValue


class AppError(Exception):
    """Application error carrying the HTTP status and the api.md error code."""

    def __init__(self, status: int, code: str, message: str, details: JsonValue = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
