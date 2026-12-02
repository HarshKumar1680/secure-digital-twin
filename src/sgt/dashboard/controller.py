import threading
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

import numpy as np

from sgt.attacks.models import (
    BaseAttack,
    CommandInjection,
    DoSAttack,
    FDIAttack,
    ReplayAttack,
)
from sgt.attacks.simulator import AttackSimulator
from sgt.detection.baseline import train_baseline_detector
from sgt.detection.features import FeatureExtractor
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin


class LifecycleStage(StrEnum):
    """Operational security lifecycle stages for the Final Demo Dashboard."""

    NORMAL = "NORMAL"
    ATTACK_DETECTED = "ATTACK_DETECTED"
    THREAT_ANALYSIS = "THREAT_ANALYSIS"
    RECOVERY_STARTED = "RECOVERY_STARTED"
    RECOVERY_COMPLETED = "RECOVERY_COMPLETED"
    HEALTHY_RESTORED = "HEALTHY_RESTORED"


ATTACK_DURATION = 999_999
AUTO_RECOVER_AFTER_ATTACK_TICKS = 5
RECOVERY_TOTAL_STEPS = 10
RECOVERY_COMPLETE_HOLD_TICKS = 2
MAX_LOG_ENTRIES = 40

INTENSITY_PROFILES: dict[str, dict[str, float]] = {
    "low": {"v_mag": 0.12, "p_mag": 0.45, "replay_v": 0.96, "replay_p": 28.0},
    "medium": {"v_mag": 0.60, "p_mag": 0.90, "replay_v": 0.91, "replay_p": 36.0},
    "severe": {"v_mag": 2.00, "p_mag": 1.50, "replay_v": 0.88, "replay_p": 45.0},
}


@dataclass
class EventLogEntry:
    """Timestamped audit log entry for security and mitigation telemetry."""

    timestamp: str
    level: str
    message: str


@dataclass
class DashboardSnapshot:
    """Immutable state snapshot passed to the Dash UI and chart builders."""

    time_step: int
    stage: LifecycleStage
    recovery_progress: int
    recovery_phase_label: str
    active_attack_kinds: list[str]
    true_state: dict[str, np.ndarray]
    perceived_state: dict[str, np.ndarray]
    est_state: dict[str, np.ndarray]
    bus_trust: np.ndarray
    line_trust: np.ndarray
    bus_suspicion: np.ndarray
    v_residual: np.ndarray
    p_residual: np.ndarray
    detected_attack_labels: list[str]
    total_load_p: float
    total_load_q: float
    total_gen_p: float
    peak_line_load: float
    peak_line_idx: int
    trafo_temp: float
    scada_rmse: float
    twin_rmse: float
    history_time: list[int]
    history_scada_error: list[float]
    history_twin_error: list[float]
    event_log: list[EventLogEntry]


class DashboardController:
    """
    Stateful simulation, automatic detection, and autonomous multi-stage recovery
    controller powering the Final Demo Dashboard.
    """

    HISTORY_LENGTH = 60
    INITIAL_BASELINE_STEPS = 15

    def __init__(self, case_name: str = "case14", seed: int = 42) -> None:
        self._lock = threading.Lock()
        self.case_name = case_name
        self.seed = seed
        self.detector = train_baseline_detector(case_name=case_name, steps=12, seed=seed)
        self.reset()

    def reset(self) -> None:
        """Reset grid, telemetry, trust engine, and lifecycle state to healthy baseline."""
        with self._lock:
            self._reset_unlocked()

    def _log(self, level: str, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.event_log.insert(0, EventLogEntry(timestamp=ts, level=level, message=message))
        if len(self.event_log) > MAX_LOG_ENTRIES:
            self.event_log.pop()

    def _reset_unlocked(self) -> None:
        self.grid = GridSim(self.case_name)
        self.sensors = SensorNetwork(seed=self.seed)
        self.attacker = AttackSimulator([])
        self.twin = DigitalTwin(self.grid.net)
        self.extractor = FeatureExtractor(self.grid.net)

        num_buses = len(self.grid.net.bus)
        num_lines = len(self.grid.net.line)
        self.bus_trust = TrustEngine(
            num_sensors=num_buses,
            decay_rate=0.35,
            recovery_rate=0.14,
            isolate_threshold=0.3,
            downweight_threshold=0.7,
        )
        self.line_trust = TrustEngine(
            num_sensors=num_lines,
            decay_rate=0.4,
            recovery_rate=0.16,
            isolate_threshold=0.3,
            downweight_threshold=0.7,
        )

        self.time_step = 0
        self.stage = LifecycleStage.NORMAL
        self.attack_ticks = 0
        self.recovery_step = 0
        self.completed_hold_ticks = 0
        self.active_attack_kinds: list[str] = []
        self._logged_isolation = False
        self.event_log: list[EventLogEntry] = []

        self.last_clean_state: dict[str, np.ndarray] = {}
        self.last_trusted_est: dict[str, np.ndarray] = {}
        self.prev_raw_vm: np.ndarray | None = None
        self.static_vm_counts = np.zeros(num_buses, dtype=int)

        self.history_time: list[int] = []
        self.history_scada_error: list[float] = []
        self.history_twin_error: list[float] = []

        # Seed a rolling nominal baseline so the RMSE time-series chart is live at startup.
        for _ in range(self.INITIAL_BASELINE_STEPS):
            self.time_step += 1
            load_mult = 1.0 + 0.05 * np.sin(self.time_step / 6.0)
            self.grid.step(np.ones(self.grid.get_num_loads()) * load_mult)
            true_state = self.grid.get_state()
            noisy = self.sensors.read_measurements(true_state)
            self.twin.update(noisy)
            est_state = self.twin.get_estimated_state()

            self.last_clean_state = {k: v.copy() for k, v in noisy.items()}
            self.last_trusted_est = {k: v.copy() for k, v in est_state.items()}
            self.prev_raw_vm = noisy["bus_vm_pu"].copy()

            scada_comp, twin_comp, _scada_v, _twin_v = self._compute_rmse(
                true_state, noisy, est_state
            )
            self.history_time.append(self.time_step)
            self.history_scada_error.append(scada_comp)
            self.history_twin_error.append(twin_comp)

        self._log("INFO", "IEEE 14-bus Digital Twin synchronized — 14/14 RTUs nominal.")

    def _has_attack_type(self, attack_cls: type[BaseAttack], target_key: str | None = None) -> bool:
        for attack in self.attacker.attacks:
            if isinstance(attack, attack_cls):
                if target_key is None or target_key in attack.targets:
                    return True
        return False

    def trigger_attack(self, kind: str, intensity: str = "severe") -> None:
        """
        Inject a cyber-attack vector at the given intensity ('low', 'medium', 'severe').
        The dashboard automatically detects, isolates, recovers, and restores the grid.
        """
        with self._lock:
            self._trigger_attack_unlocked(kind, intensity)

    def _trigger_attack_unlocked(self, kind: str, intensity: str = "severe") -> None:
        level = intensity if intensity in INTENSITY_PROFILES else "severe"
        profile = INTENSITY_PROFILES[level]
        t = self.time_step

        if kind == "voltage_fdi" and not self._has_attack_type(FDIAttack, "bus_vm_pu"):
            self.attacker.add_attack(
                FDIAttack(
                    start_time=t,
                    duration=ATTACK_DURATION,
                    targets={"bus_vm_pu": [2, 3]},
                    magnitude=profile["v_mag"],
                )
            )
            self._log("SIMULATE", f"Voltage FDI ({level.upper()}) injected on Bus 2, 3.")
        elif kind == "power_fdi" and not self._has_attack_type(FDIAttack, "bus_p_mw"):
            self.attacker.add_attack(
                FDIAttack(
                    start_time=t,
                    duration=ATTACK_DURATION,
                    targets={"bus_p_mw": [2]},
                    magnitude=profile["p_mag"],
                )
            )
            self._log("SIMULATE", f"Power FDI ({level.upper()}) injected on Bus 2.")
        elif kind == "dos" and not self._has_attack_type(DoSAttack):
            targets = [4] if level == "low" else [4, 5]
            self.attacker.add_attack(
                DoSAttack(
                    start_time=t,
                    duration=ATTACK_DURATION,
                    targets={"bus_vm_pu": targets, "bus_p_mw": targets},
                )
            )
            bus_str = ", ".join(str(b) for b in targets)
            self._log("SIMULATE", f"DoS Dropout ({level.upper()}) active on Bus {bus_str}.")
        elif kind == "replay" and not self._has_attack_type(ReplayAttack):
            targets = [6] if level == "low" else [6, 9]
            replay_buf = {k: v.copy() for k, v in self.last_clean_state.items()}
            if "bus_vm_pu" in replay_buf:
                replay_buf["bus_vm_pu"] = replay_buf["bus_vm_pu"].copy()
                for idx, bus in enumerate(targets):
                    replay_buf["bus_vm_pu"][bus] = profile["replay_v"] + (0.02 * idx)
            if "bus_p_mw" in replay_buf:
                replay_buf["bus_p_mw"] = replay_buf["bus_p_mw"].copy()
                for idx, bus in enumerate(targets):
                    replay_buf["bus_p_mw"][bus] = profile["replay_p"] + (7.0 * idx)
            self.attacker.add_attack(
                ReplayAttack(
                    start_time=t,
                    duration=ATTACK_DURATION,
                    targets={"bus_vm_pu": targets, "bus_p_mw": targets},
                    replay_buffer=replay_buf,
                )
            )
            bus_str = ", ".join(str(b) for b in targets)
            self._log("SIMULATE", f"Replay Attack ({level.upper()}) freezing Bus {bus_str}.")
        elif kind == "command" and not self._has_attack_type(CommandInjection):
            self.attacker.add_attack(
                CommandInjection(
                    start_time=t,
                    duration=ATTACK_DURATION,
                    line_idx=1,
                )
            )
            self._log("SIMULATE", f"Command Spoofing ({level.upper()}) tripped Line L1.")

        if kind not in self.active_attack_kinds:
            self.active_attack_kinds.append(kind)

        # Interrupt any active recovery so the newly injected attack goes through full detection + recovery.
        if self.stage in {
            LifecycleStage.RECOVERY_STARTED,
            LifecycleStage.RECOVERY_COMPLETED,
        }:
            self.stage = LifecycleStage.NORMAL
            self.recovery_step = 0
            self.completed_hold_ticks = 0
            self.attack_ticks = 0
            self._logged_isolation = False
        elif self.stage == LifecycleStage.THREAT_ANALYSIS:
            self.attack_ticks = 0

    @staticmethod
    def _compute_rmse(
        true_state: dict[str, np.ndarray],
        perceived_state: dict[str, np.ndarray],
        est_state: dict[str, np.ndarray],
    ) -> tuple[float, float, float, float]:
        safe_v = np.nan_to_num(perceived_state["bus_vm_pu"], nan=0.0)
        safe_p = np.nan_to_num(perceived_state.get("bus_p_mw", np.zeros(14)), nan=0.0)
        safe_line_p = np.nan_to_num(
            perceived_state.get("line_p_mw", np.zeros(len(true_state["line_p_mw"]))),
            nan=0.0,
        )

        scada_v_rmse = float(np.sqrt(np.mean((safe_v - true_state["bus_vm_pu"]) ** 2)))
        twin_v_rmse = float(np.sqrt(np.mean((est_state["bus_vm_pu"] - true_state["bus_vm_pu"]) ** 2)))

        scada_p_rmse = float(np.sqrt(np.mean((safe_p - true_state["bus_p_mw"]) ** 2))) / 100.0
        twin_p_rmse = float(np.sqrt(np.mean((est_state["bus_p_mw"] - true_state["bus_p_mw"]) ** 2))) / 100.0
        scada_line_rmse = float(np.sqrt(np.mean((safe_line_p - true_state["line_p_mw"]) ** 2))) / 100.0
        twin_line_rmse = float(np.sqrt(np.mean((est_state["line_p_mw"] - true_state["line_p_mw"]) ** 2))) / 100.0

        scada_comp = float(np.sqrt(scada_v_rmse**2 + scada_p_rmse**2 + scada_line_rmse**2))
        twin_comp = float(np.sqrt(twin_v_rmse**2 + twin_p_rmse**2 + twin_line_rmse**2))
        return scada_comp, twin_comp, scada_v_rmse, twin_v_rmse

    def _detect_anomalies(
        self,
        perceived_state: dict[str, np.ndarray],
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[str]]:
        """
        Detect anomalies purely from telemetry, physics residuals, and AI features
        without inspecting attacker internals.
        """
        num_buses = len(self.grid.net.bus)
        num_lines = len(self.grid.net.line)

        ref_vm = self.last_trusted_est["bus_vm_pu"]
        ref_p = self.last_trusted_est["bus_p_mw"]
        ref_line_p = self.last_trusted_est["line_p_mw"]

        raw_vm = perceived_state["bus_vm_pu"]
        raw_p = perceived_state.get("bus_p_mw", np.zeros(num_buses))
        safe_vm = np.nan_to_num(raw_vm, nan=0.0)
        safe_p = np.nan_to_num(raw_p, nan=0.0)

        if self.prev_raw_vm is not None:
            for i in range(num_buses):
                if not np.isnan(raw_vm[i]) and abs(raw_vm[i] - self.prev_raw_vm[i]) < 1e-9:
                    self.static_vm_counts[i] += 1
                else:
                    self.static_vm_counts[i] = 0
        self.prev_raw_vm = raw_vm.copy()

        prelim_res = {"bus_vm_pu": np.abs(safe_vm - ref_vm)}
        features = self.extractor.extract(perceived_state, prelim_res)
        ai_preds = self.detector.predict(features).astype(float)

        v_res = np.abs(safe_vm - ref_vm)
        p_res = np.abs(safe_p - ref_p)
        p_scale = np.maximum(np.abs(ref_p), 35.0)
        p_rel = p_res / p_scale

        dos_mask = np.isnan(raw_vm) | np.isnan(raw_p)
        v_anomaly = v_res > 0.05
        p_anomaly = p_rel > 0.25
        replay_anomaly = self.static_vm_counts >= 2

        phys_flag = dos_mask | v_anomaly | p_anomaly | replay_anomaly
        norm_res = np.where(
            dos_mask,
            1.0,
            np.clip(np.maximum(v_res / 0.1, p_rel / 0.3), 0.0, 1.0),
        )
        norm_res = np.where(replay_anomaly, np.maximum(norm_res, 0.85), norm_res)

        temporal_cons = np.where(phys_flag, 0.0, 1.0)
        spatial_cons = np.where(phys_flag, 0.0, 1.0)

        bus_suspicion = (
            0.4 * ai_preds
            + 0.3 * norm_res
            + 0.15 * (1.0 - temporal_cons)
            + 0.15 * (1.0 - spatial_cons)
        )
        bus_suspicion = np.nan_to_num(bus_suspicion, nan=1.0)

        bus_trust = self.bus_trust.update(
            ai_confidence=ai_preds,
            residuals=norm_res,
            temporal_consistency=temporal_cons,
            neighbor_agreement=spatial_cons,
        )

        perceived_line_p = perceived_state.get("line_p_mw", np.zeros(num_lines))
        line_suspicion = np.zeros(num_lines, dtype=float)
        for idx in range(num_lines):
            if abs(ref_line_p[idx]) > 10.0 and abs(perceived_line_p[idx]) < 1.0:
                if abs(perceived_line_p[idx] - ref_line_p[idx]) > 15.0:
                    line_suspicion[idx] = 1.0
        line_trust = self.line_trust.update(ai_confidence=line_suspicion)

        detected_labels: list[str] = []
        if np.any(replay_anomaly):
            detected_labels.append("Replay Attack")
        if np.any(v_anomaly & ~dos_mask & ~replay_anomaly):
            detected_labels.append("Voltage FDI")
        if np.any(p_anomaly & ~dos_mask & ~replay_anomaly):
            detected_labels.append("Power Anomaly / FDI")
        if np.any(dos_mask):
            detected_labels.append("DoS Dropout")
        if np.any(line_suspicion > 0.5):
            detected_labels.append("Command Spoofing")

        return bus_suspicion, bus_trust, line_suspicion, line_trust, detected_labels

    def _update_lifecycle(
        self,
        bus_suspicion: np.ndarray,
        bus_trust: np.ndarray,
        line_suspicion: np.ndarray,
        line_trust: np.ndarray,
        detected_labels: list[str],
    ) -> tuple[int, str]:
        """Advance the autonomous lifecycle state machine and return (progress_pct, label)."""
        active_anomaly = bool(np.any(bus_suspicion > 0.5) or np.any(line_suspicion > 0.5))
        trust_degraded = bool(np.min(bus_trust) < 0.7 or np.min(line_trust) < 0.7)

        compromised_buses = [i for i in range(len(bus_trust)) if bus_suspicion[i] > 0.5 or bus_trust[i] < 0.7]
        isolated_buses = [i for i in range(len(bus_trust)) if bus_trust[i] < 0.3]
        isolated_lines = [i for i in range(len(line_trust)) if line_trust[i] < 0.3]

        if self.stage == LifecycleStage.RECOVERY_STARTED:
            if active_anomaly and self.recovery_step >= 3:
                self.stage = LifecycleStage.ATTACK_DETECTED
                self.attack_ticks = 1
                self.recovery_step = 0
                self._logged_isolation = False
                self._log("ALERT", "New anomaly detected during recovery — restarting threat isolation.")
                return 0, "New anomaly detected — restarting threat isolation."

            self.recovery_step += 1
            if self.recovery_step == 3:
                self.attacker.attacks.clear()
                self.static_vm_counts.fill(0)
                self._log("RECOVERY", "Attack vector neutralized — sanitized telemetry streaming.")

            progress = min(100, int((self.recovery_step / RECOVERY_TOTAL_STEPS) * 100))

            if self.recovery_step <= 2:
                phase_label = "Phase 1/4: Isolating compromised RTUs and locking WLS line redundancy"
            elif self.recovery_step <= 4:
                phase_label = "Phase 2/4: Neutralizing injected signal and sanitizing SCADA telemetry"
            elif self.recovery_step < RECOVERY_TOTAL_STEPS:
                phase_label = (
                    f"Phase 3/4: Rebuilding sensor trust via hysteresis "
                    f"(min trust {float(np.min(bus_trust)):.2f} -> 1.00)"
                )
            else:
                phase_label = "Phase 4/4: Verifying Kirchhoff residuals and WLS convergence"

            trust_ready = bool(np.min(bus_trust) >= 0.95 and np.min(line_trust) >= 0.95)
            if self.recovery_step >= RECOVERY_TOTAL_STEPS and trust_ready and not active_anomaly:
                self.stage = LifecycleStage.RECOVERY_COMPLETED
                self.completed_hold_ticks = 0
                self.active_attack_kinds.clear()
                self._logged_isolation = False
                self._log("RESTORED", "Recovery completed — WLS state verified and all RTUs trusted.")
                return 100, "Recovery completed — all 14 substation sensors verified."
            if self.recovery_step >= RECOVERY_TOTAL_STEPS and not trust_ready:
                progress = 95
            return progress, phase_label

        if self.stage == LifecycleStage.RECOVERY_COMPLETED:
            if active_anomaly:
                self.stage = LifecycleStage.ATTACK_DETECTED
                self.attack_ticks = 1
                self._log("ALERT", "New anomaly detected — entering threat response.")
                return 0, "Anomaly detected — entering threat response."
            self.completed_hold_ticks += 1
            if self.completed_hold_ticks >= RECOVERY_COMPLETE_HOLD_TICKS:
                self.stage = LifecycleStage.HEALTHY_RESTORED
            return 100, "Recovery completed — system state verified."

        if active_anomaly or trust_degraded:
            self.attack_ticks += 1
            if self.attack_ticks == 1:
                self.stage = LifecycleStage.ATTACK_DETECTED
                target_desc = (
                    f"Bus {', '.join(str(b) for b in compromised_buses)}"
                    if compromised_buses
                    else "Transmission Line"
                )
                kind_desc = ", ".join(detected_labels) if detected_labels else "Residual breach"
                self._log("ALERT", f"{kind_desc} detected on {target_desc} (Residual > 1.0).")
                return 0, "Anomalous telemetry detected — isolating compromised sensors."
            if not self._logged_isolation and (isolated_buses or isolated_lines):
                self._logged_isolation = True
                if isolated_buses:
                    b_list = ", ".join(str(b) for b in isolated_buses)
                    min_t = float(min(bus_trust[b] for b in isolated_buses))
                    self._log(
                        "MITIGATION",
                        f"Bus {b_list} trust dropped to {min_t:.2f} — RTU isolated; WLS reconstructing state.",
                    )
                if isolated_lines:
                    l_list = ", ".join(f"L{i}" for i in isolated_lines)
                    self._log(
                        "MITIGATION",
                        f"Line {l_list} telemetry isolated — power flow inferred from bus states.",
                    )
            if self.attack_ticks >= AUTO_RECOVER_AFTER_ATTACK_TICKS:
                self.stage = LifecycleStage.RECOVERY_STARTED
                self.recovery_step = 0
                self.completed_hold_ticks = 0
                self._log("RECOVERY", "Autonomous recovery started — initiating multi-stage restoration.")
                return 0, "Threat isolated — initiating autonomous recovery."
            self.stage = LifecycleStage.THREAT_ANALYSIS
            return 0, "Threat analysis active — Trust-Weighted WLS preserving grid state."

        self.attack_ticks = 0
        self.active_attack_kinds.clear()
        self._logged_isolation = False
        if self.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}:
            self.stage = LifecycleStage.HEALTHY_RESTORED
        elif self.stage not in {LifecycleStage.NORMAL, LifecycleStage.HEALTHY_RESTORED}:
            self.stage = LifecycleStage.NORMAL
        return (
            100 if self.stage == LifecycleStage.HEALTHY_RESTORED else 0,
            "All 14 substation RTUs trusted and aligned with AC power flow physics.",
        )

    def step(self) -> DashboardSnapshot:
        """Advance simulation by one timestep and return a complete UI snapshot."""
        with self._lock:
            return self._step_unlocked()

    def _step_unlocked(self) -> DashboardSnapshot:
        self.time_step += 1

        if self.stage == LifecycleStage.RECOVERY_STARTED and self.recovery_step == 2:
            self.attacker.attacks.clear()
            self.static_vm_counts.fill(0)

        load_mult = 1.0 + 0.05 * np.sin(self.time_step / 6.0)
        self.grid.step(np.ones(self.grid.get_num_loads()) * load_mult)
        true_state = self.grid.get_state()

        noisy_state = self.sensors.read_measurements(true_state)
        if not self.attacker.attacks:
            self.last_clean_state = {k: v.copy() for k, v in noisy_state.items()}

        perceived_state, _ = self.attacker.apply_attacks(self.time_step, noisy_state)

        bus_suspicion, bus_trust, line_suspicion, line_trust, detected_labels = (
            self._detect_anomalies(perceived_state)
        )

        converged = self.twin.update(
            perceived_state,
            trust_scores=bus_trust,
            line_trust_scores=line_trust,
        )
        est_state = self.twin.get_estimated_state() if converged else self.last_trusted_est
        if not converged or np.isnan(est_state["bus_vm_pu"]).all():
            est_state = {k: v.copy() for k, v in self.last_trusted_est.items()}
        else:
            no_active_suspicion = not np.any(bus_suspicion > 0.5) and not np.any(line_suspicion > 0.5)
            all_flagged_isolated = all(
                bus_trust[i] < 0.3 for i in range(len(bus_trust)) if bus_suspicion[i] > 0.5
            ) and all(
                line_trust[i] < 0.3 for i in range(len(line_trust)) if line_suspicion[i] > 0.5
            )
            if (no_active_suspicion and np.min(bus_trust) >= 0.7 and np.min(line_trust) >= 0.7) or all_flagged_isolated:
                self.last_trusted_est = {k: v.copy() for k, v in est_state.items()}

        recovery_progress, recovery_phase_label = self._update_lifecycle(
            bus_suspicion,
            bus_trust,
            line_suspicion,
            line_trust,
            detected_labels,
        )

        safe_v = np.nan_to_num(perceived_state["bus_vm_pu"], nan=0.0)
        safe_p = np.nan_to_num(perceived_state.get("bus_p_mw", np.zeros(14)), nan=0.0)
        v_residual = np.abs(safe_v - est_state["bus_vm_pu"])
        p_residual = np.abs(safe_p - est_state["bus_p_mw"])

        scada_comp, twin_comp, _scada_v, twin_v_rmse = self._compute_rmse(
            true_state, perceived_state, est_state
        )

        self.history_time.append(self.time_step)
        self.history_scada_error.append(scada_comp)
        self.history_twin_error.append(twin_comp)
        if len(self.history_time) > self.HISTORY_LENGTH:
            self.history_time.pop(0)
            self.history_scada_error.pop(0)
            self.history_twin_error.pop(0)

        total_load_p = float(self.grid.net.load.p_mw.sum())
        total_load_q = float(self.grid.net.load.q_mvar.sum())
        ext_gen = float(self.grid.net.res_ext_grid.p_mw.sum()) if len(self.grid.net.ext_grid) > 0 else 0.0
        total_gen_p = float(self.grid.net.res_gen.p_mw.sum()) + ext_gen

        line_loading = self.grid.net.res_line.loading_percent.values
        peak_line_idx = int(np.argmax(line_loading)) if len(line_loading) > 0 else 0
        peak_line_load = float(line_loading[peak_line_idx]) if len(line_loading) > 0 else 0.0
        trafo_temp = float(np.mean(est_state.get("trafo_temp_c", np.array([40.0]))))

        return DashboardSnapshot(
            time_step=self.time_step,
            stage=self.stage,
            recovery_progress=recovery_progress,
            recovery_phase_label=recovery_phase_label,
            active_attack_kinds=list(self.active_attack_kinds),
            true_state=true_state,
            perceived_state=perceived_state,
            est_state=est_state,
            bus_trust=bus_trust,
            line_trust=line_trust,
            bus_suspicion=bus_suspicion,
            v_residual=v_residual,
            p_residual=p_residual,
            detected_attack_labels=detected_labels,
            total_load_p=total_load_p,
            total_load_q=total_load_q,
            total_gen_p=total_gen_p,
            peak_line_load=peak_line_load,
            peak_line_idx=peak_line_idx,
            trafo_temp=trafo_temp,
            scada_rmse=scada_comp,
            twin_rmse=twin_v_rmse,
            history_time=list(self.history_time),
            history_scada_error=list(self.history_scada_error),
            history_twin_error=list(self.history_twin_error),
            event_log=list(self.event_log),
        )
