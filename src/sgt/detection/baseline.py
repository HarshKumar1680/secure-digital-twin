import numpy as np

from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.twin.core import DigitalTwin

from .features import FeatureExtractor
from .models import IsoForestDetector


def train_baseline_detector(
    case_name: str = "case14",
    steps: int = 30,
    contamination: float = 0.01,
    seed: int = 42,
) -> IsoForestDetector:
    """Train an Isolation Forest detector on clean nominal grid operation."""
    grid = GridSim(case_name)
    sensors = SensorNetwork(seed=seed)
    twin = DigitalTwin(grid.net)
    extractor = FeatureExtractor(grid.net)

    feature_batches: list[np.ndarray] = []
    num_loads = grid.get_num_loads()
    for t in range(steps):
        load_mult = np.ones(num_loads) * (1.0 + 0.05 * np.sin(t / 6.0))
        grid.step(load_mult)
        true_state = grid.get_state()
        noisy_state = sensors.read_measurements(true_state)
        twin.update(noisy_state)
        residuals = twin.get_residuals(noisy_state)
        feature_batches.append(extractor.extract(noisy_state, residuals))

    detector = IsoForestDetector(contamination=contamination, random_state=seed)
    detector.fit(np.vstack(feature_batches))
    return detector
