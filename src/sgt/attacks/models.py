import numpy as np


class BaseAttack:
    def __init__(self, start_time: int, duration: int, targets: dict[str, list[int]]) -> None:
        self.start_time = start_time
        self.duration = duration
        self.targets = targets  # e.g., {"bus_vm_pu": [0, 2, 5]}

    def is_active(self, current_time: int) -> bool:
        return self.start_time <= current_time < (self.start_time + self.duration)

    def apply(self, current_time: int, state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        raise NotImplementedError

class FDIAttack(BaseAttack):
    def __init__(self, start_time: int, duration: int, targets: dict[str, list[int]], magnitude: float = 0.1) -> None:
        super().__init__(start_time, duration, targets)
        self.magnitude = magnitude

    def apply(self, current_time: int, state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        if not self.is_active(current_time):
            return state
            
        modified = state.copy()
        for key, indices in self.targets.items():
            if key in modified:
                # Duplicate array to avoid modifying original reference
                modified[key] = modified[key].copy()
                for idx in indices:
                    # Non-stealthy simple FDI: scale by (1 + magnitude)
                    modified[key][idx] *= (1.0 + self.magnitude)
        return modified

class DoSAttack(BaseAttack):
    def apply(self, current_time: int, state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        if not self.is_active(current_time):
            return state
            
        modified = state.copy()
        for key, indices in self.targets.items():
            if key in modified:
                modified[key] = modified[key].copy()
                for idx in indices:
                    # Sensor dropout drops reading to NaN or 0.
                    # Using NaN allows the state estimator to recognize missing data.
                    modified[key][idx] = np.nan
        return modified

class ReplayAttack(BaseAttack):
    def __init__(self, start_time: int, duration: int, targets: dict[str, list[int]], replay_buffer: dict[str, np.ndarray] | None = None) -> None:
        super().__init__(start_time, duration, targets)
        self.replay_buffer = replay_buffer or {}
        
    def record(self, state: dict[str, np.ndarray]) -> None:
        # Simplistic recording: save the first seen state before attack
        if not self.replay_buffer:
            for key, val in state.items():
                self.replay_buffer[key] = val.copy()

    def apply(self, current_time: int, state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        if not self.is_active(current_time):
            self.record(state) # record normal traffic
            return state
            
        modified = state.copy()
        if not self.replay_buffer:
            return modified # Nothing to replay
            
        for key, indices in self.targets.items():
            if key in modified and key in self.replay_buffer:
                modified[key] = modified[key].copy()
                for idx in indices:
                    modified[key][idx] = self.replay_buffer[key][idx]
        return modified

class CommandInjection(BaseAttack):
    """
    Simulates unauthorized physical commands (e.g., opening a line breaker).
    This alters the physical topology perception.
    """
    def __init__(self, start_time: int, duration: int, line_idx: int) -> None:
        # Targets are handled physically in the grid sim, not just sensor data.
        # But here we model the sensor spoofing part if needed, or flag it.
        super().__init__(start_time, duration, {})
        self.line_idx = line_idx
        
    def apply(self, current_time: int, state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        # A true command injection changes the physical grid state before sensors read it.
        # This implementation just zeroes out the power flow for the targeted line
        # to simulate the breaker opening in the sensor readings.
        if not self.is_active(current_time):
            return state
            
        modified = state.copy()
        for key in ["line_p_mw", "line_q_mvar", "line_i_ka"]:
            if key in modified and self.line_idx < len(modified[key]):
                modified[key] = modified[key].copy()
                modified[key][self.line_idx] = 0.0
        return modified
