import numpy as np
import pytest

from sgt.grid.profiles import LoadProfileGenerator
from sgt.grid.sim import GridSim


def test_load_network() -> None:
    """Test that all three IEEE cases can be loaded successfully."""
    sim14 = GridSim("case14")
    assert sim14.net is not None
    assert len(sim14.net.bus) == 14

    sim39 = GridSim("case39")
    assert len(sim39.net.bus) == 39

    sim118 = GridSim("case118")
    assert len(sim118.net.bus) == 118


def test_power_flow_convergence() -> None:
    """Test that AC power flow converges for a sequence of load multipliers."""
    sim = GridSim("case14")
    gen = LoadProfileGenerator(num_steps=10, seed=42)
    profiles = gen.generate(num_loads=sim.get_num_loads())

    for i in range(10):
        multiplier = profiles[i, :]
        converged = sim.step(multiplier)
        assert converged is True

        state = sim.get_state()
        assert "bus_vm_pu" in state
        assert len(state["bus_vm_pu"]) == 14
        # Voltage should be within reasonable bounds (0.8 to 1.2 pu)
        assert np.all(state["bus_vm_pu"] > 0.8)
        assert np.all(state["bus_vm_pu"] < 1.2)


def test_power_balance() -> None:
    """Test that power generation equals load plus losses."""
    sim = GridSim("case14")
    converged = sim.step(1.0)
    assert converged is True

    total_gen, total_load, total_loss = sim.check_power_balance()
    # P_gen = P_load + P_loss. Allowing small numerical tolerance.
    assert total_gen == pytest.approx(total_load + total_loss, rel=1e-3)


def test_invalid_case() -> None:
    """Test that invalid case throws ValueError."""
    with pytest.raises(ValueError):
        GridSim("case_invalid")
