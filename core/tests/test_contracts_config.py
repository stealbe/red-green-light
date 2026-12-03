import pytest
from pydantic import ValidationError

from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import GameMode, SourceMode


def test_defaults_match_documented_values():
    config = GameConfig()
    assert config.game_mode == GameMode.B
    assert config.source_mode == SourceMode.MOCK
    assert config.finish_zone_id == "finish"
    assert config.countdown_ms == 3000


def test_camel_case_wire_aliases():
    config = GameConfig.model_validate({"gameMode": "A", "playerCount": 2, "finishZoneId": "end"})
    assert config.finish_zone_id == "end"
    assert config.model_dump(by_alias=True)["playerCount"] == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"greenMinMs": 5000, "greenMaxMs": 1000},
        {"redMinMs": 5000, "redMaxMs": 1000},
        {"playerCount": 0},
        {"playerCount": 5},
        {"unknownField": 1},
        {"roundTimeoutMs": 0},
    ],
)
def test_invalid_config_is_rejected(payload):
    with pytest.raises(ValidationError):
        GameConfig.model_validate(payload)
