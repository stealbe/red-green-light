from rlgl_core.contracts.config import GameConfig
from rlgl_core.contracts.enums import GameMode, SourceMode


def test_core_package_available():
    config = GameConfig()
    assert config.game_mode == GameMode.B
    assert config.source_mode == SourceMode.MOCK
