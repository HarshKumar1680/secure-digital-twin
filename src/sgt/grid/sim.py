import warnings

import numpy as np
import pandapower as pp
import pandapower.networks as pn


class GridSim:
    """
    Wrapper for pandapower to simulate power grid networks.
    Supports IEEE 14, 39, and 118 bus systems.
    """

    def __init__(self, case_name: str = "case14") -> None:
        self.case_name = case_name
        self.net = self._load_network(case_name)
        # Store base load active and reactive power
        self.base_p_mw = self.net.load.p_mw.copy()
        self.base_q_mvar = self.net.load.q_mvar.copy()

    def _load_network(self, name: str) -> pp.pandapowerNet:
        if name == "case14":
            return pn.case14()
        elif name == "case39":
            return pn.case39()
        elif name == "case118":
            return pn.case118()
        else:
            raise ValueError(f"Unsupported case: {name}")

    def get_num_loads(self) -> int:
        return len(self.net.load)

    def step(self, load_multiplier: float | np.ndarray = 1.0) -> bool:
        """
        Apply load multiplier and run AC power flow.
        Returns True if converged, False otherwise.
        """
        self.net.load.p_mw = self.base_p_mw * load_multiplier
        self.net.load.q_mvar = self.base_q_mvar * load_multiplier

        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=DeprecationWarning, module=r"pandapower\..*")
                pp.runpp(self.net, enforce_q_lims=True, numba=False)
            return bool(self.net["converged"])
        except pp.LoadflowNotConverged:
            return False

    def get_state(self) -> dict[str, np.ndarray]:
        """
        Extract voltage magnitude and angle, current, and power flows.
        """
        state = {
            "bus_vm_pu": self.net.res_bus.vm_pu.values.copy(),
            "bus_va_degree": self.net.res_bus.va_degree.values.copy(),
            "bus_p_mw": self.net.res_bus.p_mw.values.copy(),
            "bus_q_mvar": self.net.res_bus.q_mvar.values.copy(),
            "line_p_mw": self.net.res_line.p_from_mw.values.copy(),
            "line_q_mvar": self.net.res_line.q_from_mvar.values.copy(),
            "line_i_ka": self.net.res_line.i_from_ka.values.copy(),
            # Frequency proxy: steady state power flow implies nominal frequency (60Hz)
            "frequency_hz": np.full(len(self.net.bus), 60.0),
        }
        return state

    def check_power_balance(self) -> tuple[float, float, float]:
        """
        Returns (total_gen, total_load, total_loss) in MW.
        total_gen should be approximately equal to total_load + total_loss.
        """
        total_gen = self.net.res_gen.p_mw.sum() + self.net.res_ext_grid.p_mw.sum()
        total_load = self.net.res_load.p_mw.sum()
        total_loss = self.net.res_line.pl_mw.sum() + self.net.res_trafo.pl_mw.sum()
        return float(total_gen), float(total_load), float(total_loss)
