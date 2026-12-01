import numpy as np
import pandapower as pp
from pandapower.estimation import estimate


class DigitalTwin:
    """
    Digital Twin Core maintaining the logical state of the grid.
    Performs state estimation based on noisy sensor readings.
    """
    def __init__(self, base_net: pp.pandapowerNet) -> None:
        import copy
        self.net = copy.deepcopy(base_net)
        # Clear existing measurements if any
        self.net.measurement.drop(self.net.measurement.index, inplace=True)
        # Initialize transformer temperatures (ambient ~ 40 C)
        self.trafo_temp = np.full(len(self.net.trafo), 40.0)

    def _setup_measurements(self, noisy_state: dict[str, np.ndarray], trust_scores: np.ndarray | None = None) -> None:
        """
        Populate the measurement table with noisy state data for state estimation.
        Trust scores inflate standard deviation or isolate (remove) the measurement.
        """
        self.net.measurement.drop(self.net.measurement.index, inplace=True)
        
        # Base standard deviations
        base_std_v = 0.001
        base_std_pq = 0.01
        
        for i, bus in enumerate(self.net.bus.index):
            trust = trust_scores[i] if trust_scores is not None else 1.0
            
            # If completely isolated, do not add measurements for this bus at all
            if trust < 0.3:
                continue
                
            # If down-weighted, inflate std_dev (variance) exponentially
            # A score of 0.7 gives multiplier 1.0, a score of 0.3 gives multiplier 100.0
            std_multiplier = 1.0
            if trust < 0.7:
                std_multiplier = 1.0 + 99.0 * ((0.7 - trust) / 0.4)
                
            vm = noisy_state["bus_vm_pu"][i]
            if not np.isnan(vm):
                pp.create_measurement(
                    self.net, meas_type="v", element_type="bus", value=vm,
                    std_dev=base_std_v * std_multiplier, element=bus
                )
                
            p_mw = noisy_state["bus_p_mw"][i]
            if not np.isnan(p_mw):
                pp.create_measurement(
                    self.net, meas_type="p", element_type="bus", value=p_mw,
                    std_dev=base_std_pq * std_multiplier, element=bus
                )
                
            q_mvar = noisy_state["bus_q_mvar"][i]
            if not np.isnan(q_mvar):
                pp.create_measurement(
                    self.net, meas_type="q", element_type="bus", value=q_mvar,
                    std_dev=base_std_pq * std_multiplier, element=bus
                )

        # Add line measurements to provide redundancy so the network remains observable 
        # even if several bus RTUs are completely isolated.
        base_std_line = 0.005
        if "line_p_mw" in noisy_state:
            for i, line in enumerate(self.net.line.index):
                p_mw = noisy_state["line_p_mw"][i]
                if not np.isnan(p_mw):
                    pp.create_measurement(
                        self.net, meas_type="p", element_type="line", value=p_mw,
                        std_dev=base_std_line, element=line, side="from"
                    )
        
        if "line_q_mvar" in noisy_state:
            for i, line in enumerate(self.net.line.index):
                q_mvar = noisy_state["line_q_mvar"][i]
                if not np.isnan(q_mvar):
                    pp.create_measurement(
                        self.net, meas_type="q", element_type="line", value=q_mvar,
                        std_dev=base_std_line, element=line, side="from"
                    )

    def update(self, noisy_state: dict[str, np.ndarray], trust_scores: np.ndarray | None = None) -> bool:
        """
        Run WLS state estimation using the sensor readings and trust mechanism.
        """
        self._setup_measurements(noisy_state, trust_scores)
        try:
            # Run state estimation
            success = estimate(self.net, init="flat")
            
            # Update transformer temperature model based on loading
            if success:
                loading = self.net.res_trafo_est.loading_percent.values.copy()
                loading[np.isnan(loading)] = 0.0
                # Simple thermal model: temp = ambient(40) + loading * 0.5
                target_temp = 40.0 + loading * 0.5
                # Exponential smoothing
                self.trafo_temp = 0.9 * self.trafo_temp + 0.1 * target_temp
                
            return bool(success)
        except Exception:  # noqa: BLE001
            return False

    def get_estimated_state(self) -> dict[str, np.ndarray]:
        """
        Return the estimated state including voltages, power flows, and thermal conditions.
        """
        num_buses = len(self.net.bus)
        num_lines = len(self.net.line)
        
        bus_p = self.net.res_bus_est.p_mw.values.copy() if (hasattr(self.net, "res_bus_est") and "p_mw" in self.net.res_bus_est) else np.zeros(num_buses)
        bus_q = self.net.res_bus_est.q_mvar.values.copy() if (hasattr(self.net, "res_bus_est") and "q_mvar" in self.net.res_bus_est) else np.zeros(num_buses)
        
        line_p = self.net.res_line_est.p_from_mw.values.copy() if (hasattr(self.net, "res_line_est") and "p_from_mw" in self.net.res_line_est) else np.zeros(num_lines)
        line_loading = self.net.res_line_est.loading_percent.values.copy() if (hasattr(self.net, "res_line_est") and "loading_percent" in self.net.res_line_est) else np.zeros(num_lines)
        
        state = {
            "bus_vm_pu": self.net.res_bus_est.vm_pu.values.copy(),
            "bus_va_degree": self.net.res_bus_est.va_degree.values.copy(),
            "bus_p_mw": bus_p,
            "bus_q_mvar": bus_q,
            "line_p_mw": line_p,
            "line_loading_percent": line_loading,
            "trafo_temp_c": self.trafo_temp.copy()
        }
        return state
        
    def get_residuals(self, noisy_state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """
        Compute the absolute error between raw measurements and estimated state per sensor.
        """
        est_state = self.get_estimated_state()
        residuals = {}
        for key in ["bus_vm_pu", "bus_va_degree", "bus_p_mw", "bus_q_mvar"]:
            if key in noisy_state and key in est_state:
                residuals[key] = np.abs(noisy_state[key] - est_state[key])
        return residuals
