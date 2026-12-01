import numpy as np
import pytest

from sgt.attacks.models import CommandInjection, DoSAttack, FDIAttack, ReplayAttack
from sgt.attacks.simulator import AttackSimulator


@pytest.fixture
def dummy_state() -> dict[str, np.ndarray]:
    return {
        "bus_vm_pu": np.array([1.0, 1.0, 1.0]),
        "line_p_mw": np.array([50.0, 60.0])
    }

def test_fdi_attack(dummy_state: dict[str, np.ndarray]) -> None:
    attack = FDIAttack(start_time=1, duration=5, targets={"bus_vm_pu": [1]}, magnitude=0.2)
    sim = AttackSimulator([attack])
    
    # Time 0: inactive
    state, labels = sim.apply_attacks(0, dummy_state)
    assert state["bus_vm_pu"][1] == 1.0
    assert labels["bus_vm_pu"][1] == 0
    
    # Time 2: active
    state, labels = sim.apply_attacks(2, dummy_state)
    assert state["bus_vm_pu"][1] == pytest.approx(1.2)
    assert labels["bus_vm_pu"][1] == 1
    
    # Time 10: inactive
    state, labels = sim.apply_attacks(10, dummy_state)
    assert state["bus_vm_pu"][1] == 1.0
    assert labels["bus_vm_pu"][1] == 0

def test_dos_attack(dummy_state: dict[str, np.ndarray]) -> None:
    attack = DoSAttack(start_time=0, duration=2, targets={"bus_vm_pu": [0]})
    sim = AttackSimulator([attack])
    
    # Time 0: active
    state, labels = sim.apply_attacks(0, dummy_state)
    assert np.isnan(state["bus_vm_pu"][0])
    assert labels["bus_vm_pu"][0] == 1
    
    # Time 3: inactive
    state, labels = sim.apply_attacks(3, dummy_state)
    assert not np.isnan(state["bus_vm_pu"][0])

def test_replay_attack(dummy_state: dict[str, np.ndarray]) -> None:
    attack = ReplayAttack(start_time=1, duration=3, targets={"bus_vm_pu": [2]})
    sim = AttackSimulator([attack])
    
    # Time 0: inactive, records normal traffic (vm=1.0)
    sim.apply_attacks(0, dummy_state)
    
    # Time 1: active, true state changes to 0.5, but replay forces it to 1.0
    changed_state = dummy_state.copy()
    changed_state["bus_vm_pu"] = np.array([1.0, 1.0, 0.5])
    
    state, labels = sim.apply_attacks(1, changed_state)
    assert state["bus_vm_pu"][2] == 1.0  # replayed value
    assert labels["bus_vm_pu"][2] == 1

def test_command_injection(dummy_state: dict[str, np.ndarray]) -> None:
    attack = CommandInjection(start_time=0, duration=5, line_idx=1)
    sim = AttackSimulator([attack])
    
    state, _labels = sim.apply_attacks(2, dummy_state)
    # Line 1 power flow drops to 0.0
    assert state["line_p_mw"][1] == 0.0
    assert state["line_p_mw"][0] == 50.0  # untouched
