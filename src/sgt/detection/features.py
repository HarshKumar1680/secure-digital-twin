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

        self.neighbors: dict[int, list[int]] = {}
        for bus in self.net.bus.index:
            lines = self.net.line[(self.net.line.from_bus == bus) | (self.net.line.to_bus == bus)]
            connected = set(lines.from_bus) | set(lines.to_bus)
            if len(self.net.trafo) > 0:
                trafos = self.net.trafo[(self.net.trafo.hv_bus == bus) | (self.net.trafo.lv_bus == bus)]
                connected |= set(trafos.hv_bus) | set(trafos.lv_bus)
            connected.discard(bus)
            self.neighbors[int(bus)] = sorted(int(n) for n in connected)

    def extract(self, current_state: dict[str, np.ndarray], residuals: dict[str, np.ndarray]) -> np.ndarray:
        """
        Extract per-bus features:
        [vm, va, p, q, freq, roc_vm, residual_vm, neighbor_vm_mean].
        """
        vm_arr = np.nan_to_num(current_state["bus_vm_pu"], nan=0.0)
        va_arr = np.nan_to_num(current_state["bus_va_degree"], nan=0.0)
        num_buses = len(vm_arr)
        p_arr = np.nan_to_num(current_state.get("bus_p_mw", np.zeros(num_buses)), nan=0.0)
        q_arr = np.nan_to_num(current_state.get("bus_q_mvar", np.zeros(num_buses)), nan=0.0)
        freq_arr = np.nan_to_num(current_state.get("frequency_hz", np.full(num_buses, 60.0)), nan=60.0)
        res_vm_arr = np.nan_to_num(residuals.get("bus_vm_pu", np.zeros(num_buses)), nan=1.0)
        prev_vm_arr = (
            np.nan_to_num(self.prev_state["bus_vm_pu"], nan=0.0)
            if self.prev_state is not None
            else None
        )

        features = np.zeros((num_buses, 8), dtype=float)
        for i in range(num_buses):
            vm = float(vm_arr[i])
            roc_vm = vm - float(prev_vm_arr[i]) if prev_vm_arr is not None else 0.0
            neighbor_buses = self.neighbors.get(i, [])
            neighbor_vm_mean = (
                float(np.mean([vm_arr[n] for n in neighbor_buses])) if neighbor_buses else vm
            )
            features[i] = [
                vm,
                float(va_arr[i]),
                float(p_arr[i]),
                float(q_arr[i]),
                float(freq_arr[i]),
                roc_vm,
                float(res_vm_arr[i]),
                neighbor_vm_mean,
            ]

        self.prev_state = {k: v.copy() for k, v in current_state.items()}
        return features
