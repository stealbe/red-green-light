from rlgl_core.contracts.enums import GameMode

from .base import RuleSet, Verdict
from .mode_a import ModeARules
from .mode_b import ModeBRules


def rules_for(mode: GameMode) -> RuleSet:
    return ModeARules() if mode == GameMode.A else ModeBRules()


__all__ = ["ModeARules", "ModeBRules", "RuleSet", "Verdict", "rules_for"]
