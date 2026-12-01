# Attack Catalog

## 1. False Data Injection (FDI)
*   **Mechanism**: The attacker injects a malicious vector into specific sensor readings.
*   **Parameters**: `start_time`, `duration`, `targets` (dict of sensor keys to indices), `magnitude` (percentage change).
*   **Effect**: Modifies the voltage, current, or power flow readings by the specified magnitude. Stealthy FDI mathematically bypasses state estimation residuals, while non-stealthy FDI acts as gross errors.

## 2. Denial of Service (DoS) / Sensor Dropout
*   **Mechanism**: The attacker floods the communication channel, causing the control center to stop receiving data from the targeted sensors.
*   **Parameters**: `start_time`, `duration`, `targets`.
*   **Effect**: The targeted sensor values drop to `NaN`, rendering them unobservable in that timestep. The Digital Twin must isolate them and estimate missing values.

## 3. Replay Attack
*   **Mechanism**: The attacker records a steady-state operational window and replays it during a physical disturbance (e.g., a fault or load spike) to mask the anomaly.
*   **Parameters**: `start_time`, `duration`, `targets`.
*   **Effect**: During the attack window, the sensor readings are substituted with stale data recorded prior to the attack start time.

## 4. Command Injection
*   **Mechanism**: The attacker spoofs a control signal, such as opening a transmission line breaker, without authorization.
*   **Parameters**: `start_time`, `duration`, `line_idx`.
*   **Effect**: The line power flows and currents drop to zero instantly. The state estimator must reconcile this topology change against the rest of the network's physics to determine if it was a physical fault or a cyber attack.
