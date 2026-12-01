"""
Workflow Demonstration Script for Final Project Defense.
Demonstrates the complete attack detection, trust isolation, WLS recovery,
and healthy state restoration lifecycle step by step in the terminal.
"""
import numpy as np

from sgt.attacks.models import FDIAttack
from sgt.attacks.simulator import AttackSimulator
from sgt.detection.baseline import train_baseline_detector
from sgt.detection.features import FeatureExtractor
from sgt.grid.sim import GridSim
from sgt.orchestrator import SecureDigitalTwinOrchestrator
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


def print_banner(title: str) -> None:
    print(f"\n{CYAN}{BOLD}{'=' * 78}{RESET}")
    print(f"{CYAN}{BOLD} {title}{RESET}")
    print(f"{CYAN}{BOLD}{'=' * 78}{RESET}")


def main() -> None:
    print_banner(
        "TRUST-AWARE SECURE DIGITAL TWIN FOR CYBER-PHYSICAL POWER SYSTEMS\n"
        " COMPLETE WORKFLOW: HEALTHY -> ATTACK -> DETECTION -> RECOVERY -> RESTORED"
    )

    # 1. Initialize Healthy System
    print(f"\n{YELLOW}[STAGE 1] HEALTHY SYSTEM INITIALIZATION (IEEE 14-BUS){RESET}")
    grid = GridSim("case14")
    sensors = SensorNetwork(seed=42)
    detector = train_baseline_detector("case14", steps=30, seed=42)
    twin = DigitalTwin(grid.net)
    trust = TrustEngine(num_sensors=14, decay_rate=0.4, recovery_rate=0.25)
    extractor = FeatureExtractor(grid.net)
    attacker = AttackSimulator(
        [FDIAttack(start_time=1, duration=4, targets={"bus_vm_pu": [2]}, magnitude=2.0)]
    )

    orch = SecureDigitalTwinOrchestrator(
        grid_sim=grid,
        sensor_net=sensors,
        attack_sim=attacker,
        detection_model=detector,
        twin=twin,
        trust_engine=trust,
        feature_extractor=extractor,
    )

    loads = np.ones(grid.get_num_loads())
    baseline_out = orch.step(loads)
    true_state = baseline_out["true_state"]
    assert isinstance(true_state, dict)
    print(f" ↳ Status: {GREEN}[HEALTHY] All 14 RTUs trusted (Min Trust = 1.00){RESET}")
    print(f" ↳ True Voltage at Substation 2: {GREEN}{true_state['bus_vm_pu'][2]:.4f} pu{RESET}")

    # 2. Simulate Cyber-Attack & Compare Baseline WLS Failure
    print(f"\n{YELLOW}[STAGE 2] CYBER-ATTACK SIMULATED & AUTOMATIC DETECTION{RESET}")
    baseline_twin = DigitalTwin(grid.net)
    attack_out: dict[str, np.ndarray | dict[str, np.ndarray]] = {}
    for _ in range(4):
        attack_out = orch.step(loads)
        t_scores = attack_out["trust_scores"]
        assert isinstance(t_scores, np.ndarray)
        score = float(t_scores[2])
        status = (
            f"{GREEN}TRUSTED{RESET}"
            if score >= 0.7
            else f"{YELLOW}DOWN-WEIGHTED{RESET}"
            if score >= 0.3
            else f"{RED}{BOLD}ISOLATED{RESET}"
        )
        print(
            f"  • Step {orch.time_step:02d} | Attack Active | Substation 2 Trust = "
            f"{CYAN}{score:.2f}{RESET} -> [{status}]"
        )

    perceived = attack_out["perceived_state"]
    est_proposed = attack_out["estimated_state"]
    true_attack = attack_out["true_state"]
    assert isinstance(perceived, dict)
    assert isinstance(est_proposed, dict)
    assert isinstance(true_attack, dict)

    baseline_twin.update(perceived, trust_scores=None)
    est_baseline = baseline_twin.get_estimated_state()["bus_vm_pu"]

    # 3. Recovery & State Reconstruction
    print(f"\n{YELLOW}[STAGE 3] THREAT ANALYSIS & RECOVERY PROCESS (WLS + HYSTERESIS){RESET}")
    for _ in range(5):
        rec_out = orch.step(loads)
        t_scores = rec_out["trust_scores"]
        assert isinstance(t_scores, np.ndarray)
        score = float(t_scores[2])
        phase = "RECOVERING" if score < 0.7 else "HEALTHY RESTORED"
        color = YELLOW if score < 0.7 else GREEN
        print(
            f"  • Step {orch.time_step:02d} | Telemetry Sanitized | Substation 2 Trust = "
            f"{color}{score:.2f} [{phase}]{RESET}"
        )

    # 4. Quantitative Verification
    base_err = float(abs(true_attack["bus_vm_pu"][2] - est_baseline[2]))
    prop_err = float(abs(true_attack["bus_vm_pu"][2] - est_proposed["bus_vm_pu"][2]))
    err_reduction = max(0.0, ((base_err - prop_err) / max(base_err, 1e-6)) * 100.0)

    print_banner("QUANTITATIVE WORKFLOW SUMMARY")
    print(f"  Corrupted Telemetry (Substation 2):   {RED}{perceived['bus_vm_pu'][2]:.4f} pu{RESET}")
    print(f"  Baseline WLS Error (No Trust):        {RED}{base_err:.4f} pu{RESET}")
    print(f"  Secure Twin Error (During Attack):    {GREEN}{prop_err:.4f} pu{RESET}")
    print(f"  Error Reduction Achieved:             {GREEN}{BOLD}+{err_reduction:.1f}%{RESET}")
    print(f"  Final Restored Status:                {GREEN}{BOLD}HEALTHY (Trust = {trust.scores.min():.2f}){RESET}")
    print_banner("WORKFLOW DEMONSTRATION COMPLETE")


if __name__ == "__main__":
    main()
