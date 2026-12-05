from rlgl_core.contracts.enums import GamePhase, ObservationScope, PlayerStatus, RoundEndReason
from rlgl_core.contracts.game import GameSession
from rlgl_core.contracts.observations import MotionObservation

from .base import RuleSet, Verdict, is_decisive, is_red_move


class ModeARules(RuleSet):
    """Full build: 2-4 tracked participants.

    Only person-scoped observations of a bound track are decisive; an unattributable
    observation never eliminates anyone. The first valid finish-zone entry during GREEN wins.
    Host override of the finish is not assumed for A.
    """

    supports_manual_finish = False

    def evaluate(self, session: GameSession, observation: MotionObservation) -> Verdict:
        if observation.scope != ObservationScope.PERSON:
            return Verdict()
        player = next((p for p in session.players if p.track_id == observation.track_id), None)
        if player is None:
            return Verdict()
        active = player.status == PlayerStatus.ACTIVE
        finish = (
            active
            and session.phase.type == GamePhase.GREEN
            and is_decisive(observation)
            and observation.zone_id == session.config.finish_zone_id
        )
        return Verdict(
            player_id=player.player_id,
            violation=active and is_red_move(session, observation),
            finish=finish,
        )

    def round_end_after_violation(self, session: GameSession) -> RoundEndReason | None:
        if any(p.status == PlayerStatus.ACTIVE for p in session.players):
            return None
        return RoundEndReason.ALL_ELIMINATED
