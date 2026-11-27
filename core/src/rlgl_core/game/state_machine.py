from ..contracts.enums import GamePhase

class StateMachine:
    dict_transitions = {
            GamePhase.IDLE: {GamePhase.COUNTDOWN},
            GamePhase.COUNTDOWN: {GamePhase.GREEN, GamePhase.FINISHED},
            GamePhase.GREEN: {GamePhase.RED_GRACE, GamePhase.FINISHED},
            GamePhase.RED_GRACE: {GamePhase.RED, GamePhase.FINISHED},
            GamePhase.RED: {GamePhase.FINISHED, GamePhase.GREEN},
            GamePhase.FINISHED: {GamePhase.IDLE},
        }
    def can_transition(self, current_phase: GamePhase, new_phase: GamePhase) -> bool:
        return new_phase in self.dict_transitions.get(current_phase, set())

    def transition(self, current_phase: GamePhase, new_phase: GamePhase) -> GamePhase:
        if not self.can_transition(current_phase, new_phase):
            raise ValueError(f"Cannot transition from {current_phase} to {new_phase}")
        return new_phase