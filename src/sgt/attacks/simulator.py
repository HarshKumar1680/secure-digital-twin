import numpy as np

from .models import BaseAttack


class AttackSimulator:
    """
    Orchestrates multiple attacks and generates a labeled dataset.
    """
    def __init__(self, attacks: list[BaseAttack] | None = None) -> None:
        self.attacks = attacks or []

    def add_attack(self, attack: BaseAttack) -> None:
        self.attacks.append(attack)

    def apply_attacks(self, current_time: int, state: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
        """
        Applies active attacks to the sensor state.
        Returns: (attacked_state, labels)
        Where labels is a dict mirroring the state keys, with 1 indicating attacked, 0 normal.
        """
        attacked_state = state.copy()
        labels = {}
        for key, value in state.items():
            labels[key] = np.zeros_like(value, dtype=int)

        for attack in self.attacks:
            attacked_state = attack.apply(current_time, attacked_state)
            if attack.is_active(current_time):
                # Update labels based on targets
                for key, indices in attack.targets.items():
                    if key in labels:
                        for idx in indices:
                            labels[key][idx] = 1

        return attacked_state, labels
