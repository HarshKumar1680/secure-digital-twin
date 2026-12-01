import numpy as np


class LoadProfileGenerator:
    """
    Generates time-varying load profiles (daily pattern plus stochastic noise).
    """

    def __init__(
        self, num_steps: int = 24, noise_std: float = 0.05, seed: int = 42
    ) -> None:
        self.num_steps = num_steps
        self.noise_std = noise_std
        self.rng = np.random.default_rng(seed)

    def generate(self, num_loads: int = 1) -> np.ndarray:
        """
        Generates a 2D array of shape (num_steps, num_loads) representing
        load multipliers for each step and each load.
        """
        # Time array spanning a full day
        t = np.linspace(0, 2 * np.pi, self.num_steps, endpoint=False)

        # Base daily curve: peak around middle of day, dip at night
        # Mean 1.0, variation +/- 0.3
        base_curve = 1.0 - 0.3 * np.cos(t)

        # Expand for all loads
        base_curve_2d = np.tile(base_curve, (num_loads, 1)).T

        # Add stochastic noise per load
        noise = self.rng.normal(0, self.noise_std, size=(self.num_steps, num_loads))

        profiles = base_curve_2d + noise

        # Clip to ensure no negative or unrealistically high loads
        return np.clip(profiles, 0.1, 2.0)
