from typing import Self

from pydantic import Field, model_validator

from .base import ContractModel, DurationMs, Identifier, PositiveDurationMs
from .enums import GameMode, SourceMode


class GameConfig(ContractModel):
    game_mode: GameMode = GameMode.B
    player_count: int = Field(default=1, ge=1, le=4)
    source_mode: SourceMode = SourceMode.MOCK
    countdown_ms: DurationMs = 3000
    green_min_ms: PositiveDurationMs = 3000
    green_max_ms: PositiveDurationMs = 7000
    red_min_ms: PositiveDurationMs = 2000
    red_max_ms: PositiveDurationMs = 5000
    red_grace_ms: DurationMs = 500
    round_timeout_ms: PositiveDurationMs = 60000
    observation_max_age_ms: PositiveDurationMs = 1000
    unknown_abort_ms: PositiveDurationMs = 5000
    finish_zone_id: Identifier = "finish"
    seed: int | None = None

    @model_validator(mode="after")
    def validate_ranges(self) -> Self:
        if self.green_min_ms > self.green_max_ms or self.red_min_ms > self.red_max_ms:
            raise ValueError("Invalid phase duration range")
        if self.game_mode == GameMode.A and self.player_count < 2:
            raise ValueError("Game mode A requires 2-4 players")
        return self
