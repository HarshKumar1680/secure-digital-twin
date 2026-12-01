import numpy as np


class SensorNetwork:
    """
    Models SCADA, PMU, and Smart Meter sensors by adding configurable noise
    to the true physical grid state.
    """
    def __init__(
        self, pmu_noise: float = 0.001, scada_noise: float = 0.01, meter_noise: float = 0.05, seed: int = 42
    ) -> None:
        self.rng = np.random.default_rng(seed)
        self.pmu_noise = pmu_noise
        self.scada_noise = scada_noise
        self.meter_noise = meter_noise

    def read_measurements(self, true_state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """
        Adds Gaussian noise to the true state based on the sensor type.
        """
        noisy_state = {}
        for key, value in true_state.items():
            if "va_degree" in key or "vm_pu" in key:
                # Voltage measurements are typically captured by PMUs or highly accurate SCADA
                std_dev = self.pmu_noise
            elif "p_mw" in key or "q_mvar" in key or "i_ka" in key:
                # Power flows and currents are standard SCADA or Smart Meter data
                std_dev = self.scada_noise
            else:
                std_dev = self.meter_noise

            # Add proportional noise (relative error)
            noise = self.rng.normal(0, std_dev, size=value.shape)
            noisy_state[key] = value + noise * np.abs(value)
            
            # Special case for angles (can be near zero)
            if "va_degree" in key:
                noisy_state[key] = value + self.rng.normal(0, std_dev * 10, size=value.shape)

        return noisy_state
