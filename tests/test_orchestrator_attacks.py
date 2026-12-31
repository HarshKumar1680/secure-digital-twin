import numpy as np
import pytest

from sgt.attacks.models import BaseAttack, DoSAttack, FDIAttack, ReplayAttack
from sgt.attacks.simulator import AttackSimulator
from sgt.detection.baseline import train_baseline_detector
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import IsoForestDetector
from sgt.grid.sim import GridSim
from sgt.orchestrator import SecureDigitalTwinOrchestrator
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin

START, STEPS = 3, 10


@pytest.fixture(scope="module")
def detector() -> IsoForestDetector:
    return train_baseline_detector("case14", steps=30, seed=42)


def run(detector: IsoForestDetector, attacks: list[BaseAttack]) -> tuple[np.ndarray, float]:
    """Return the final trust scores and the largest voltage error, under a slowly rising load."""
    grid = GridSim("case14")
    trust = TrustEngine(num_sensors=14)
    orchestrator = SecureDigitalTwinOrchestrator(
        grid, SensorNetwork(seed=1), AttackSimulator(attacks), detector,
        DigitalTwin(grid.net), trust, FeatureExtractor(grid.net),
    )
    worst = 0.0
    for step in range(START + STEPS):
        out = orchestrator.step(np.full(grid.get_num_loads(), 0.85 + 0.03 * step))
        true, estimated = out["true_state"], out["estimated_state"]
        assert isinstance(true, dict) and isinstance(estimated, dict)
        worst = max(worst, float(np.max(np.abs(true["bus_vm_pu"] - estimated["bus_vm_pu"]))))
    return trust.scores.copy(), worst


@pytest.mark.parametrize("kind", ["fdi_small", "fdi_large", "dos", "replay"])
def test_attacked_sensor_is_isolated_and_the_estimate_stays_accurate(detector: IsoForestDetector, kind: str) -> None:
    bus = 5
    target = {"bus_vm_pu": [bus]}
    attack: BaseAttack = {
        "fdi_small": FDIAttack(START, STEPS, target, magnitude=0.10),
        "fdi_large": FDIAttack(START, STEPS, target, magnitude=0.50),
        "dos": DoSAttack(START, STEPS, target),
        "replay": ReplayAttack(START, STEPS, target),
    }[kind]
    trust, worst_error = run(detector, [attack])
    assert trust[bus] < 0.3
    assert np.min(np.delete(trust, bus)) >= 0.7
    assert worst_error < 0.01


def test_no_sensor_is_isolated_without_an_attack(detector: IsoForestDetector) -> None:
    trust, worst_error = run(detector, [])
    assert np.min(trust) >= 0.7
    assert worst_error < 0.01
