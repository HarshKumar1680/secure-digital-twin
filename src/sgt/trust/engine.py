import numpy as np


class TrustEngine:
    """
    Computes and maintains a dynamic trust score for each sensor.
    """
    def __init__(
        self, 
        num_sensors: int, 
        decay_rate: float = 0.2, 
        recovery_rate: float = 0.05, 
        isolate_threshold: float = 0.3,
        downweight_threshold: float = 0.7
    ) -> None:
        self.num_sensors = num_sensors
        self.scores = np.ones(num_sensors, dtype=float)
        
        self.decay_rate = decay_rate
        self.recovery_rate = recovery_rate
        self.isolate_threshold = isolate_threshold
        self.downweight_threshold = downweight_threshold

    @property
    def trust_scores(self) -> np.ndarray:
        """Alias for scores for convenience and backward compatibility."""
        return self.scores

    def update(
        self, 
        ai_confidence: np.ndarray, 
        residuals: np.ndarray | None = None, 
        temporal_consistency: np.ndarray | None = None, 
        neighbor_agreement: np.ndarray | None = None
    ) -> np.ndarray:
        """
        Update the trust scores based on current timestep data.
        
        Args:
            ai_confidence: Array of shape (num_sensors,) where 1.0 means 100% confidence of attack.
            residuals: Normalized physical residuals [0, 1]. Defaults to ai_confidence.
            temporal_consistency: Array [0, 1] where 1.0 means highly consistent with previous steps. Defaults to (1 - ai_confidence).
            neighbor_agreement: Array [0, 1] where 1.0 means highly consistent with neighbors. Defaults to (1 - ai_confidence).
            
        Returns:
            Updated trust scores.
        """
        if residuals is None:
            residuals = ai_confidence
        if temporal_consistency is None:
            temporal_consistency = 1.0 - ai_confidence
        if neighbor_agreement is None:
            neighbor_agreement = 1.0 - ai_confidence
        # Calculate an instantaneous "suspicion" score [0, 1]
        # High suspicion means we should decay trust.
        # Weights can be adjusted. We heavily weight AI and physics.
        suspicion = (0.4 * ai_confidence) + (0.3 * residuals) + (0.15 * (1.0 - temporal_consistency)) + (0.15 * (1.0 - neighbor_agreement))
        # If any input was NaN (e.g., missing sensor data), treat it as highly suspicious
        suspicion = np.nan_to_num(suspicion, nan=1.0)
        
        for i in range(self.num_sensors):
            if suspicion[i] > 0.5:
                # Active anomaly detected, apply rapid decay proportional to suspicion
                drop = self.decay_rate * suspicion[i]
                self.scores[i] = max(0.0, self.scores[i] - drop)
            else:
                # Normal operation, slowly recover
                # Recovery is slower than decay to prevent oscillating trust
                gain = self.recovery_rate * (1.0 - suspicion[i])
                self.scores[i] = min(1.0, self.scores[i] + gain)
                
        return self.scores.copy()

    def get_sensor_states(self) -> np.ndarray:
        """
        Categorizes sensors into 2: Trusted, 1: Down-weighted, 0: Isolated.
        """
        states = np.zeros(self.num_sensors, dtype=int)
        for i in range(self.num_sensors):
            if self.scores[i] >= self.downweight_threshold:
                states[i] = 2  # Trusted
            elif self.scores[i] >= self.isolate_threshold:
                states[i] = 1  # Down-weighted
            else:
                states[i] = 0  # Isolated
        return states
