from rlgl_core.contracts.enums import ObservationScope, PlayerStatus, RoundEndReason
from rlgl_core.contracts.game import GameSession
from rlgl_core.contracts.observations import MotionObservation

from .base import RuleSet, Verdict, is_red_move


class ModeBRules(RuleSet):
    """Minimal build: one participant or anonymous zone motion, host confirms finish.

    The first confirmed RED violation ends the round. Zone observations carry no identity;
    they are attributed to a participant only when the roster has exactly one player.
    """

    supports_manual_finish = True

    def evaluate(self, session: GameSession, observation: MotionObservation) -> Verdict:
        sole = session.players[0] if len(session.players) == 1 else None
        if observation.scope == ObservationScope.PERSON and sole is None:
            return Verdict()
        player_id = sole.player_id if sole is not None else None
        attributable = sole is None or sole.status == PlayerStatus.ACTIVE
        return Verdict(
            player_id=player_id,
            violation=attributable and is_red_move(session, observation),
        )

    def round_end_after_violation(self, session: GameSession) -> RoundEndReason | None:
        return RoundEndReason.VIOLATION
