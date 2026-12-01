import numpy as np
import pandapower as pp


class FeatureExtractor:
    """
    Extracts time-series and spatial features for AI detection models.
    Yields a feature matrix of shape (num_buses, num_features).
    """
    def __init__(self, net: pp.pandapowerNet) -> None:
        self.net = net
        self.prev_state: dict[str, np.ndarray] | None = None
        
        # Precompute neighbors for each bus
        self.neighbors: dict[int, list[int]] = {}
        for bus in self.net.bus.index:
            lines = self.net.line[(self.net.line.from_bus == bus) | (self.net.line.to_bus == bus)]
            connected = set(lines.from_bus) | set(lines.to_bus)
            connected.discard(bus)
            self.neighbors[bus] = list(connected)

    def extract(self, current_state: dict[str, np.ndarray], residuals: dict[str, np.ndarray]) -> np.ndarray:
        """
        Extracts features per bus.
        Features: [vm, va, p, q, freq, roc_vm, residual_vm, neighbor_vm_mean]
        """
        num_buses = len(current_state["bus_vm_pu"])
        num_features = 8
        X = np.zeros((num_buses, num_features))
        
        freq_array = current_state.get("frequency_hz", np.full(num_buses, 60.0))
        res_vm_array = residuals.get("bus_vm_pu", np.zeros(num_buses))
        
        for i in range(num_buses):
            vm = current_state["bus_vm_pu"][i]
            va = current_state["bus_va_degree"][i]
            p = current_state.get("bus_p_mw", np.zeros(num_buses))[i]
            q = current_state.get("bus_q_mvar", np.zeros(num_buses))[i]
            freq = freq_array[i]
            
            roc_vm = 0.0
            if self.prev_state is not None:
                roc_vm = vm - self.prev_state["bus_vm_pu"][i]
                
            residual_vm = res_vm_array[i]
            
            # Neighbor mean
            neighbor_buses = self.neighbors.get(i, [])
            if neighbor_buses:
                neighbor_vm_mean = float(np.mean([current_state["bus_vm_pu"][n] for n in neighbor_buses]))
            else:
                neighbor_vm_mean = vm
                
            X[i] = [vm, va, p, q, freq, roc_vm, residual_vm, neighbor_vm_mean]
            
        self.prev_state = current_state.copy()
        return X
