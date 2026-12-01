import numpy as np

from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import DetectionModel
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin


class SecureDigitalTwinOrchestrator:
    """
    Central pipeline orchestrator.
    Grid -> Sensors -> Attacks -> Detection -> Trust -> Twin
    """
    def __init__(
        self,
        grid_sim: GridSim,
        sensor_net: SensorNetwork,
        attack_sim: AttackSimulator,
        detection_model: DetectionModel,
        twin: DigitalTwin,
        trust_engine: TrustEngine,
        feature_extractor: FeatureExtractor
    ) -> None:
        self.grid = grid_sim
        self.sensors = sensor_net
        self.attacker = attack_sim
        self.detector = detection_model
        self.twin = twin
        self.trust = trust_engine
        self.extractor = feature_extractor
        
        self.time_step = 0

    def step(self, load_multiplier: np.ndarray) -> dict[str, np.ndarray | dict[str, np.ndarray]]:
        """
        Executes one full timestep of the framework.
        """
        # 1. Physical Grid Simulation
        self.grid.step(load_multiplier)
        true_state = self.grid.get_state()
        
        # 2. Sensor Layer (Noise)
        noisy_state = self.sensors.read_measurements(true_state)
        
        # 3. Communication / Attack Layer
        attacked_state, labels = self.attacker.apply_attacks(self.time_step, noisy_state)
        
        # 4. Preliminary Digital Twin Update (to get residuals)
        # In a real scenario, state estimation is run before trust isolation to get residuals,
        # or residuals are computed from the previous step's trusted state.
        self.twin.update(attacked_state)
        residuals = self.twin.get_residuals(attacked_state)
        
        # 5. AI Detection Layer
        features = self.extractor.extract(attacked_state, residuals)
        # Assuming the model returns a binary 1D array of predictions per sensor (e.g., bus)
        ai_preds = self.detector.predict(features)
        ai_confidence = ai_preds.astype(float) # Simplification: 1.0 or 0.0
        
        # 6. Trust Engine Update
        # Derive dummy metrics for temporal and spatial consistency (to be fully modeled if needed)
        temporal_cons = np.ones(self.trust.num_sensors)
        spatial_cons = np.ones(self.trust.num_sensors)
        
        res_vm = residuals.get("bus_vm_pu", np.zeros(self.trust.num_sensors))
        norm_res = np.clip(res_vm / 0.1, 0.0, 1.0) # Normalize residuals assuming >0.1 is bad
        
        trust_scores = self.trust.update(ai_confidence, norm_res, temporal_cons, spatial_cons)
        sensor_states = self.trust.get_sensor_states()
        
        # 7. Final State Estimation (Action / Recovery phase)
        # Down-weight and isolate untrusted sensors before final reconciliation
        self.twin.update(attacked_state, trust_scores)
        
        self.time_step += 1
        
        return {
            "true_state": true_state,
            "perceived_state": attacked_state,
            "estimated_state": self.twin.get_estimated_state(),
            "trust_scores": trust_scores,
            "sensor_states": sensor_states,
            "true_labels": labels.get("bus_vm_pu", np.zeros(self.trust.num_sensors))
        }
