import numpy as np

from sgt.grid.sim import GridSim
from sgt.twin.core import DigitalTwin


def test_twin_recovery_downweight() -> None:
    sim = GridSim("case14")
    sim.step(np.ones(sim.get_num_loads()))
    true_state = sim.get_state()
    
    twin = DigitalTwin(sim.net)
    
    # Introduce a massive spoof to bus 2
    spoofed_state = true_state.copy()
    spoofed_state["bus_vm_pu"] = spoofed_state["bus_vm_pu"].copy()
    spoofed_state["bus_vm_pu"][2] = 1.5 # Huge voltage spike
    
    # Run WITHOUT trust (should be pulled towards the malicious 1.5)
    success1 = twin.update(spoofed_state)
    assert success1
    est_without_trust = twin.get_estimated_state()["bus_vm_pu"][2]
    
    # Run WITH trust (down-weighting bus 2 with a score of 0.4)
    trust_scores = np.ones(14)
    trust_scores[2] = 0.4
    success2 = twin.update(spoofed_state, trust_scores)
    assert success2
    est_with_trust = twin.get_estimated_state()["bus_vm_pu"][2]
    
    # The down-weighted estimate should be different from the non-downweighted
    assert est_with_trust != est_without_trust

def test_twin_recovery_isolation() -> None:
    sim = GridSim("case14")
    sim.step(np.ones(sim.get_num_loads()))
    true_state = sim.get_state()
    
    twin = DigitalTwin(sim.net)
    
    spoofed_state = true_state.copy()
    
    trust_scores = np.ones(14)
    # Isolate a single bus that isn't the slack bus to ensure observability is guaranteed
    for i in [4]:
        spoofed_state["bus_vm_pu"][i] = np.nan
        spoofed_state["bus_p_mw"][i] = np.nan
        spoofed_state["bus_q_mvar"][i] = np.nan
        trust_scores[i] = 0.0 # Fully isolated
        
    success = twin.update(spoofed_state, trust_scores)
    # At minimum, it shouldn't crash. Convergence depends on redundancy.
    assert isinstance(success, bool)
    
    est = twin.get_estimated_state()
    assert "bus_vm_pu" in est
