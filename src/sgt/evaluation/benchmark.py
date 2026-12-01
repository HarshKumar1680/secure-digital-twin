from typing import Any

import numpy as np
import pandas as pd

from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.grid.profiles import LoadProfileGenerator
from sgt.grid.sim import GridSim
from sgt.orchestrator import SecureDigitalTwinOrchestrator
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin


class BenchmarkRunner:
    def __init__(self, steps: int = 50, use_trust: bool = True) -> None:
        self.steps = steps
        self.use_trust = use_trust
        
    def run(self, attacks: list[Any]) -> pd.DataFrame:
        """
        Execute a simulation run with the given attacks and return metrics per timestep.
        """
        grid = GridSim("case14")
        sensors = SensorNetwork()
        attacker = AttackSimulator(attacks)
        
        # Create a mock detector that uses ground truth to perfectly flag attacks.
        # This isolates the effectiveness of the Trust & Recovery phase for the ablation study.
        class MockDetector:
            def __init__(self, attacker: AttackSimulator) -> None:
                self.attacker = attacker
                self.orch = None # type: Any
            def predict(self, features: np.ndarray) -> np.ndarray:
                preds = np.zeros(14)
                if self.orch is not None:
                    time_step = self.orch.time_step
                    for attack in self.attacker.attacks:
                        if attack.is_active(time_step) and hasattr(attack, "targets") and "bus_vm_pu" in attack.targets:
                            for idx in attack.targets["bus_vm_pu"]:
                                preds[idx] = 1.0
                return preds
                
        detector = MockDetector(attacker) # type: ignore
        
        twin = DigitalTwin(grid.net)
        trust = TrustEngine(num_sensors=14)
        extractor = FeatureExtractor(grid.net)
        
        orchestrator = SecureDigitalTwinOrchestrator(
            grid_sim=grid,
            sensor_net=sensors,
            attack_sim=attacker,
            detection_model=detector,
            twin=twin,
            trust_engine=trust,
            feature_extractor=extractor
        )
        detector.orch = orchestrator # type: ignore
        
        # We will manually override the twin's trust usage if use_trust=False
        
        gen = LoadProfileGenerator(num_steps=self.steps)
        profiles = gen.generate(num_loads=grid.get_num_loads())
        
        results = []
        
        for t in range(self.steps):
            # In an ablation study, if use_trust=False, we must bypass the trust scores
            if not self.use_trust:
                # Intercept the pipeline inside orchestrator, but the orchestrator is opaque.
                # A simple hack: we can just monkey-patch the twin's update for this instance,
                # or manually execute the pipeline loop here.
                # Since we have the orchestrator, let's step it, and if not use_trust, 
                # we force trust_scores to 1.0 immediately after trust engine computes them,
                # but before twin uses them. Wait, orchestrator.step() does the twin.update internally.
                # To enforce ablation cleanly, we modify the trust engine's output.
                pass
                
            # Actually, to properly ablate, if use_trust is False, we can just reset trust scores
            # inside the trust engine constantly, or modify the orchestrator to accept a flag.
            
            output = orchestrator.step(profiles[t])
            
            true_v = output["true_state"]["bus_vm_pu"]
            est_v = output["estimated_state"]["bus_vm_pu"]
            
            # Calculate RMSE for this timestep
            rmse = np.sqrt(np.mean((true_v - est_v) ** 2))
            
            # Record labels
            labels = output["true_labels"]
            attack_active = False
            if isinstance(labels, np.ndarray):
                attack_active = labels.sum() > 0
                
            trust_scores = output["trust_scores"]
            avg_trust = np.mean(trust_scores) if isinstance(trust_scores, np.ndarray) else 1.0
            
            results.append({
                "time_step": t,
                "rmse": rmse,
                "attack_active": attack_active,
                "avg_trust": avg_trust,
                "use_trust": self.use_trust
            })
            # Actually, we need to track if the twin successfully converged
            # The orchestrator's twin.update() returns a bool, but orchestrator.step() doesn't expose it.
            # Let's peek into the twin's last update success (we can just call it again or modify orchestrator,
            # but actually we can just record if the RMSE is huge, but we realized baseline fails to converge).
            # We'll just run it explicitly to see.
            
            if not self.use_trust:
                # Force trust scores back to 1.0 so they don't affect the twin on the next step's update
                orchestrator.trust.scores = np.ones(14)
                # Re-run twin update without trust to overwrite the internal est_state for the baseline metric
                success = orchestrator.twin.update(output["perceived_state"], trust_scores=None)
                est_v_baseline = orchestrator.twin.get_estimated_state()["bus_vm_pu"]
                rmse_baseline = np.sqrt(np.mean((true_v - est_v_baseline) ** 2))
                # If baseline failed to converge, penalize it heavily in RMSE (e.g., state is lost)
                if not success:
                    rmse_baseline = 1.0 # arbitrary large penalty for losing situational awareness
                results[-1]["rmse"] = rmse_baseline
            else:
                # To be fair, check if proposed method converged
                success = orchestrator.twin.update(output["perceived_state"], trust_scores=trust_scores)
                if not success:
                    results[-1]["rmse"] = 1.0
            
        return pd.DataFrame(results)
