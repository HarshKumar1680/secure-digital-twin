import argparse

import numpy as np

from sgt.attacks.models import FDIAttack
from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import IsoForestDetector
from sgt.grid.profiles import LoadProfileGenerator
from sgt.grid.sim import GridSim
from sgt.orchestrator import SecureDigitalTwinOrchestrator
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Secure Digital Twin Pipeline")
    parser.add_argument("--steps", type=int, default=10, help="Number of timesteps to run")
    args = parser.parse_args()

    # Initialize components
    grid = GridSim("case14")
    sensors = SensorNetwork()
    
    # Pre-train a dummy IsoForest on flat data so it doesn't crash on predict
    detector = IsoForestDetector()
    detector.fit(np.zeros((14, 8)))
    
    twin = DigitalTwin(grid.net)
    trust = TrustEngine(num_sensors=14)
    extractor = FeatureExtractor(grid.net)
    
    # Simple attack scheduled
    attacker = AttackSimulator([
        FDIAttack(start_time=5, duration=3, targets={"bus_vm_pu": [2]}, magnitude=0.2)
    ])
    
    orchestrator = SecureDigitalTwinOrchestrator(
        grid_sim=grid,
        sensor_net=sensors,
        attack_sim=attacker,
        detection_model=detector,
        twin=twin,
        trust_engine=trust,
        feature_extractor=extractor
    )
    
    gen = LoadProfileGenerator(num_steps=args.steps)
    profiles = gen.generate(num_loads=grid.get_num_loads())
    
    print("--- Starting Secure Digital Twin Orchestrator ---")
    for t in range(args.steps):
        output = orchestrator.step(profiles[t])
        trust_scores = output["trust_scores"]
        if isinstance(trust_scores, np.ndarray):
            trust_avg = np.mean(trust_scores)
        else:
            trust_avg = 1.0
        
        true_labels = output["true_labels"]
        if isinstance(true_labels, np.ndarray):
            attack_active = true_labels.sum() > 0
        else:
            attack_active = False
            
        print(f"Step {t:02d} | Attack Active: {attack_active} | Avg Trust: {trust_avg:.3f}")
        
    print("--- Pipeline Execution Complete ---")

if __name__ == "__main__":
    main()
