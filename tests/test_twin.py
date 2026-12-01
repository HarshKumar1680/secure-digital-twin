import numpy as np

from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.twin.core import DigitalTwin


def test_sensor_noise() -> None:
    """Test that sensors apply different levels of Gaussian noise."""
    sim = GridSim("case14")
    sim.step(1.0)
    true_state = sim.get_state()
    
    sensors = SensorNetwork(pmu_noise=0.001, scada_noise=0.01, meter_noise=0.05)
    noisy_state = sensors.read_measurements(true_state)
    
    assert "bus_vm_pu" in noisy_state
    # Check that it's noisy but close
    mae = np.mean(np.abs(true_state["bus_vm_pu"] - noisy_state["bus_vm_pu"]))
    assert mae > 0.0  # it is noisy
    assert mae < 0.01 # but close due to pmu noise

def test_twin_sync_accuracy() -> None:
    """Test that twin state estimation converges and approximates true state."""
    sim = GridSim("case14")
    sim.step(1.0)
    true_state = sim.get_state()
    
    sensors = SensorNetwork()
    noisy_state = sensors.read_measurements(true_state)
    
    twin = DigitalTwin(sim.net)
    success = twin.update(noisy_state)
    assert success is True
    
    est_state = twin.get_estimated_state()
    # Estimated voltage should be close to true voltage
    mae = np.mean(np.abs(true_state["bus_vm_pu"] - est_state["bus_vm_pu"]))
    assert mae < 0.1  # Within 10% error
    
    # Residuals should be computed
    res = twin.get_residuals(noisy_state)
    assert "bus_vm_pu" in res
    assert np.mean(res["bus_vm_pu"]) >= 0.0
