import numpy as np

from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import IsoForestDetector
from sgt.grid.sim import GridSim
from sgt.orchestrator import SecureDigitalTwinOrchestrator
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin


def test_pipeline_integration() -> None:
    grid = GridSim("case14")
    sensors = SensorNetwork()
    attacker = AttackSimulator([]) # No attacks
    twin = DigitalTwin(grid.net)
    trust = TrustEngine(num_sensors=14)
    extractor = FeatureExtractor(grid.net)
    
    # Train dummy model
    detector = IsoForestDetector()
    detector.fit(np.zeros((14, 8)))
    
    orchestrator = SecureDigitalTwinOrchestrator(
        grid_sim=grid,
        sensor_net=sensors,
        attack_sim=attacker,
        detection_model=detector,
        twin=twin,
        trust_engine=trust,
        feature_extractor=extractor
    )
    
    # Run 3 timesteps
    loads = np.ones(grid.get_num_loads())
    
    for _ in range(3):
        out = orchestrator.step(loads)
        
        # Verify types and presence of keys
        assert "true_state" in out
        assert "trust_scores" in out
        assert "sensor_states" in out
        
        trust_scores = out["trust_scores"]
        assert isinstance(trust_scores, np.ndarray)
        assert np.mean(trust_scores) >= 0.9
        
    assert orchestrator.time_step == 3
