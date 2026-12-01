# Threat Model

## Attacker Capabilities and Assumptions
The threat model assumes a sophisticated adversary with partial to full knowledge of the power grid's topology, line parameters (admittance matrix), and operational baseline.
*   **Access**: The attacker has compromised the communication network (e.g., substation LAN, WAN connecting PMUs to the control center) or directly compromised edge sensors (e.g., smart meters, remote terminal units).
*   **Constraints**: The attacker cannot manipulate all sensors simultaneously. A maximum compromise threshold (e.g., 10-30% of total sensors) is assumed. The core digital twin infrastructure and the decision engine at the control center are assumed to be secure and uncompromised.
*   **Objective**: The primary objective is to alter the control center's perception of the physical grid state without being detected by traditional Bad Data Detection (BDD) systems, potentially leading to incorrect load shedding, generator dispatch errors, or masking a physical attack.

## Attack Surface and Vectors

### 1. False Data Injection (FDI)
*   **Stealthy FDI**: The attacker calculates an injection vector $a$ such that $a = Hc$, where $H$ is the Jacobian/measurement matrix and $c$ is the arbitrary state change. This mathematically bypasses WLS residual checks.
*   **Non-Stealthy FDI**: Random noise or gross errors are injected into sensor readings. These are easier to detect but can cause localized denial of observability if injected aggressively.

### 2. Denial of Service (DoS) / Sensor Dropout
*   The attacker floods the communication channels or disables edge devices, preventing sensor data from reaching the digital twin. This leads to missing data points at specific time steps, threatening the mathematical observability of the grid.

### 3. Replay Attacks
*   The attacker records legitimate sensor traffic during a normal operational window and replays it during a physical disturbance or a separate cyber attack. This forces the digital twin to perceive a steady state while the actual grid is experiencing anomalies.

### 4. Command Injection
*   Though primarily targeting actuators, in this framework, command injection is modeled as unauthorized breaker open/close signals. The twin must reconcile the physical topology change against sensor readings to detect if the command was legitimate or malicious.
