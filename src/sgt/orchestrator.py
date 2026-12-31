import numpy as np

from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import DetectionModel
from sgt.detection.physics import TelemetryCheck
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
        
        self.telemetry_check = TelemetryCheck(trust_engine.num_sensors)
        self.trusted_estimate: dict[str, np.ndarray] | None = None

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
        
        # 4. Reference state: the last estimate made without suspicious sensors
        if self.trusted_estimate is None:
            self.twin.update(attacked_state)
            self.trusted_estimate = self.twin.get_estimated_state()
        reference = self.trusted_estimate

        # 5. Detection Layer: physics checks and the AI model
        findings = self.telemetry_check.check(attacked_state, reference)
        safe_vm = np.nan_to_num(attacked_state["bus_vm_pu"], nan=0.0)
        features = self.extractor.extract(
            attacked_state, {"bus_vm_pu": np.abs(safe_vm - reference["bus_vm_pu"])}
        )
        ai_confidence = self.detector.predict(features).astype(float)

        # 6. Trust Engine Update
        consistency = np.where(findings.flagged, 0.0, 1.0)
        trust_scores = self.trust.update(ai_confidence, findings.severity, consistency, consistency)
        sensor_states = self.trust.get_sensor_states()
        
        # 7. Final State Estimation (Action / Recovery phase)
        # Down-weight untrusted sensors, and leave out readings that failed a physics check
        # at once, so an attack cannot change the reference before trust has dropped.
        if self.twin.update(attacked_state, np.where(findings.flagged, 0.0, trust_scores)):
            self.trusted_estimate = self.twin.get_estimated_state()

        self.time_step += 1
        
        return {
            "true_state": true_state,
            "perceived_state": attacked_state,
            "estimated_state": self.twin.get_estimated_state(),
            "trust_scores": trust_scores,
            "sensor_states": sensor_states,
            "true_labels": labels.get("bus_vm_pu", np.zeros(self.trust.num_sensors))
        }
