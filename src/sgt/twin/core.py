import copy
import warnings

import numpy as np
import pandapower as pp
import pandas as pd
from pandapower.estimation import estimate


class DigitalTwin:
    """
    Digital Twin Core maintaining the logical state of the grid.
    Performs trust-weighted WLS state estimation based on noisy sensor readings.
    """

    def __init__(self, base_net: pp.pandapowerNet) -> None:
        self.net = copy.deepcopy(base_net)
        self._meas_columns = list(self.net.measurement.columns)
        self.net.measurement = pd.DataFrame(columns=self._meas_columns)
        self.trafo_temp = np.full(len(self.net.trafo), 40.0)
        self._has_warm_state = False

        # Precompute static bus-to-position map for fast shunt reactive compensation.
        self._shunt_entries: list[tuple[int, float]] = []
        if len(self.net.shunt) > 0:
            bus_lookup = {int(bus_id): pos for pos, bus_id in enumerate(self.net.bus.index)}
            for _, row in self.net.shunt.iterrows():
                if not bool(row.get("in_service", True)):
                    continue
                pos = bus_lookup.get(int(row["bus"]))
                if pos is not None:
                    self._shunt_entries.append((pos, float(row["q_mvar"]) * float(row.get("step", 1.0))))

    def _setup_measurements(
        self,
        noisy_state: dict[str, np.ndarray],
        trust_scores: np.ndarray | None = None,
        line_trust_scores: np.ndarray | None = None,
    ) -> None:
        """
        Populate the measurement table with noisy state data for state estimation.
        Trust scores inflate standard deviation or isolate (remove) compromised measurements.
        """
        base_std_v = 0.001
        base_std_pq = 1.0

        shunt_q = np.zeros(len(self.net.bus), dtype=float)
        for pos, q_nom in self._shunt_entries:
            vm_val = noisy_state["bus_vm_pu"][pos]
            vm_sq = float(vm_val * vm_val) if not np.isnan(vm_val) else 1.0
            shunt_q[pos] += q_nom * vm_sq

        rows: list[tuple[None, str, str, int, float, float, str | None]] = []

        for i, bus in enumerate(self.net.bus.index):
            trust = float(trust_scores[i]) if trust_scores is not None else 1.0
            if trust < 0.3:
                continue

            std_multiplier = 1.0 if trust >= 0.7 else 1.0 + 99.0 * ((0.7 - trust) / 0.4)
            bus_id = int(bus)

            vm = noisy_state["bus_vm_pu"][i]
            if not np.isnan(vm):
                rows.append((None, "v", "bus", bus_id, float(vm), base_std_v * std_multiplier, None))

            p_mw = noisy_state["bus_p_mw"][i]
            if not np.isnan(p_mw):
                rows.append((None, "p", "bus", bus_id, float(p_mw), base_std_pq * std_multiplier, None))

            q_mvar = noisy_state["bus_q_mvar"][i]
            if not np.isnan(q_mvar):
                rows.append((None, "q", "bus", bus_id, float(q_mvar) - shunt_q[i], base_std_pq * std_multiplier, None))

        # Line measurements preserve topological observability when bus RTUs are isolated.
        base_std_line = 0.5
        for key, meas_type in [("line_p_mw", "p"), ("line_q_mvar", "q")]:
            if key not in noisy_state:
                continue
            for i, line in enumerate(self.net.line.index):
                line_trust = float(line_trust_scores[i]) if line_trust_scores is not None else 1.0
                if line_trust < 0.3:
                    continue
                line_multiplier = 1.0 if line_trust >= 0.7 else 1.0 + 99.0 * ((0.7 - line_trust) / 0.4)
                val = noisy_state[key][i]
                if not np.isnan(val):
                    rows.append((None, meas_type, "line", int(line), float(val), base_std_line * line_multiplier, "from"))

        df = pd.DataFrame(rows, columns=self._meas_columns)
        if not df.empty:
            df["element"] = df["element"].astype(np.uint32)
            df["value"] = df["value"].astype(float)
            df["std_dev"] = df["std_dev"].astype(float)
        self.net.measurement = df

    def update(
        self,
        noisy_state: dict[str, np.ndarray],
        trust_scores: np.ndarray | None = None,
        line_trust_scores: np.ndarray | None = None,
    ) -> bool:
        """Run WLS state estimation using sensor readings and dynamic trust weights."""
        self._setup_measurements(noisy_state, trust_scores, line_trust_scores)
        init_mode = "results" if self._has_warm_state else "flat"
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", module=r"pandapower\..*")
                result = estimate(self.net, init=init_mode)

            success = bool(result.get("success", False)) if isinstance(result, dict) else bool(result)
            if not success and init_mode == "results":
                with warnings.catch_warnings():
                    warnings.filterwarnings("ignore", module=r"pandapower\..*")
                    result = estimate(self.net, init="flat")
                success = bool(result.get("success", False)) if isinstance(result, dict) else bool(result)

            if success:
                self._has_warm_state = True
                loading = self.net.res_trafo_est.loading_percent.values.copy()
                loading[np.isnan(loading)] = 0.0
                target_temp = 40.0 + loading * 0.5
                self.trafo_temp = 0.9 * self.trafo_temp + 0.1 * target_temp

            return success
        except Exception:  # noqa: BLE001
            self._has_warm_state = False
            return False

    def get_estimated_state(self) -> dict[str, np.ndarray]:
        """Return the estimated state including voltages, power flows, and thermal conditions."""
        num_buses = len(self.net.bus)
        num_lines = len(self.net.line)

        bus_p = (
            self.net.res_bus_est.p_mw.values.copy()
            if (hasattr(self.net, "res_bus_est") and "p_mw" in self.net.res_bus_est)
            else np.zeros(num_buses)
        )
        bus_q = (
            self.net.res_bus_est.q_mvar.values.copy()
            if (hasattr(self.net, "res_bus_est") and "q_mvar" in self.net.res_bus_est)
            else np.zeros(num_buses)
        )
        line_p = (
            self.net.res_line_est.p_from_mw.values.copy()
            if (hasattr(self.net, "res_line_est") and "p_from_mw" in self.net.res_line_est)
            else np.zeros(num_lines)
        )
        line_loading = (
            self.net.res_line_est.loading_percent.values.copy()
            if (hasattr(self.net, "res_line_est") and "loading_percent" in self.net.res_line_est)
            else np.zeros(num_lines)
        )

        return {
            "bus_vm_pu": self.net.res_bus_est.vm_pu.values.copy(),
            "bus_va_degree": self.net.res_bus_est.va_degree.values.copy(),
            "bus_p_mw": bus_p,
            "bus_q_mvar": bus_q,
            "line_p_mw": line_p,
            "line_loading_percent": line_loading,
            "trafo_temp_c": self.trafo_temp.copy(),
        }

    def get_residuals(self, noisy_state: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """Compute the absolute error between raw measurements and estimated state per sensor."""
        est_state = self.get_estimated_state()
        residuals: dict[str, np.ndarray] = {}
        for key in ["bus_vm_pu", "bus_va_degree", "bus_p_mw", "bus_q_mvar"]:
            if key in noisy_state and key in est_state:
                residuals[key] = np.abs(noisy_state[key] - est_state[key])
        return residuals
