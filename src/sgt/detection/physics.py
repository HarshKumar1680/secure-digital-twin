from dataclasses import dataclass

import numpy as np


@dataclass
class TelemetryFindings:
    """Per-bus results of the physics checks."""

    missing: np.ndarray  # no reading (denial of service)
    voltage: np.ndarray  # voltage far from the last trusted estimate
    power: np.ndarray  # power far from the last trusted estimate
    frozen: np.ndarray  # the same reading again and again (replay)
    severity: np.ndarray  # how far off the reading is, from 0 to 1

    @property
    def flagged(self) -> np.ndarray:
        flagged: np.ndarray = self.missing | self.voltage | self.power | self.frozen
        return flagged


class TelemetryCheck:
    """
    Compares raw bus telemetry with the last trusted grid estimate.
    It sees only the telemetry, never the attacker's settings.
    """

    def __init__(self, num_buses: int) -> None:
        self.repeats = np.zeros(num_buses, dtype=int)
        self.previous_vm: np.ndarray | None = None

    def forget_repeats(self) -> None:
        self.repeats.fill(0)

    def check(self, telemetry: dict[str, np.ndarray], trusted: dict[str, np.ndarray]) -> TelemetryFindings:
        vm = telemetry["bus_vm_pu"]
        p = telemetry.get("bus_p_mw", np.zeros(len(vm)))

        # Real sensors are noisy, so an exact repeat means the reading is not live.
        if self.previous_vm is not None:
            repeated = ~np.isnan(vm) & (np.abs(vm - self.previous_vm) < 1e-9)
            self.repeats = np.where(repeated, self.repeats + 1, 0)
        self.previous_vm = vm.copy()

        missing = np.isnan(vm) | np.isnan(p)
        vm_error = np.abs(np.nan_to_num(vm, nan=0.0) - trusted["bus_vm_pu"])
        p_error = np.abs(np.nan_to_num(p, nan=0.0) - trusted["bus_p_mw"])
        p_error = p_error / np.maximum(np.abs(trusted["bus_p_mw"]), 35.0)
        frozen = self.repeats >= 2

        severity = np.clip(np.maximum(vm_error / 0.1, p_error / 0.3), 0.0, 1.0)
        severity = np.where(missing, 1.0, severity)
        severity = np.where(frozen, np.maximum(severity, 0.85), severity)
        return TelemetryFindings(missing, vm_error > 0.05, p_error > 0.25, frozen, severity)
