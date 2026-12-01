# Comprehensive Project Guide: Trust-Aware Secure Digital Twin for Smart Power Grids

## 1. Executive Summary & Core Motivation
Modern smart power grids rely heavily on cyber-physical systems (CPS) to operate efficiently. Remote Terminal Units (RTUs) deployed across the grid continuously measure voltages and power flows, sending this telemetry to a central control center. However, this communication layer is vulnerable to cyber-attacks. If a hacker intercepts and alters this telemetry (False Data Injection), the control center's state estimators will calculate incorrect physics, potentially leading to catastrophic power failures or blackouts.

**The Goal of this Project:** To build a "Secure Digital Twin" that not only *detects* when sensors are hacked using Artificial Intelligence, but physically *recovers* the grid's state by dynamically isolating the lying sensors and mathematically reconstructing the truth using the laws of physics.

---

## 2. The Physical Layer: Grid Topology (IEEE 14-Bus System)
The physical simulation uses `pandapower` to model the standardized **IEEE 14-Bus System**.
*   **Buses (14 total):** These are electrical substations. Every bus has an RTU sensor attached to it measuring voltage (`bus_vm_pu`).
*   **Generators (5 total):** Power sources. Bus 0 is the "Slack Bus" (main grid reference). Buses 1, 2, 5, and 7 are PV buses (smaller local generators).
*   **Loads (11 total):** Cities and factories drawing power. To make the simulation realistic, these loads fluctuate randomly over time, causing the grid's natural voltages to constantly shift.
*   **Transmission Lines (20 total):** High-voltage cables bridging the buses. These lines follow Kirchhoff's laws. The power flowing through a line is strictly mathematically tied to the voltages at the two buses it connects.

---

## 3. The Communication Layer: Sensor Network & Noise
In reality, sensors are never perfect.
*   **Gaussian Noise:** Our `SensorNetwork` module intentionally injects tiny amounts of random mathematical noise (Gaussian noise) into the true physical readings before sending them to the twin. This makes the data realistic.
*   **Measurement Redundancy:** We don't just measure voltage. We also measure Active Power (P) and Reactive Power (Q) flowing across the transmission lines. This redundancy is what allows the Digital Twin to verify if a voltage reading is real.

---

## 4. The Threat Model: Attack Simulator
The `AttackSimulator` sits between the sensors and the control center. It can execute four distinct cyber-attacks:

1.  **False Data Injection (FDI):** The attacker hacks an RTU and scales or perturbs voltage or active power readings (e.g., changing a safe `1.0 pu` voltage reading to `3.0 pu` or injecting a `+150%` power spike).
2.  **Denial of Service (DoS):** The attacker floods the communication network, preventing RTU data from reaching the control center (`NaN` dropout).
3.  **Replay Attack:** The attacker records a snapshot of historical telemetry and replays frozen values while the physical grid shifts.
4.  **Command Spoofing:** The attacker spoofs an unauthorized breaker trip on a transmission line (forcing line flow telemetry to `0.0 MW`).

---

## 5. The Brains: AI Detection Engine
Standard physical detectors (like Chi-Square tests) can be fooled by perfectly crafted "stealthy" FDI attacks. To prevent this, we use an AI-driven approach.
*   **Isolation Forest:** An unsupervised machine learning algorithm trained on normal grid fluctuations.
*   **Spatio-Temporal Features:** The AI doesn't just look at the data *right now*. It looks at the *history* (temporal) of the sensor, and compares it to its *neighboring sensors* (spatial). If Bus 2 suddenly jumps to 3.0 pu, but Bus 1 and Bus 3 (which are physically connected to it) stay completely normal, the AI knows Bus 2 is lying.

---

## 6. The Security Logic: Dynamic Trust Engine
This is the core novelty of the project. Instead of simply screaming "ATTACK!" and shutting down, the system assigns a **Trust Score (0.0 to 1.0)** to every single sensor.
*   **Decay (Penalty):** If the AI flags a sensor, its trust score rapidly decays (e.g., drops by 0.2 per timestep).
*   **Hysteresis (Recovery):** If the attack ends, the trust score recovers very slowly (e.g., 0.05 per timestep). This prevents an attacker from rapidly toggling their hack on and off to bypass the system.
*   **Thresholds:**
    *   **Trust > 0.7:** Normal operation.
    *   **Trust < 0.7:** Suspicious. The twin begins trusting the sensor less.
    *   **Trust < 0.3:** Untrusted. The twin completely deletes the sensor's data from its memory.

---

## 7. The Actuator: Digital Twin & State Estimation
The Digital Twin uses an algorithm called **Weighted Least Squares (WLS)**.
*   **Standard WLS:** It takes hundreds of noisy sensor readings and uses physics equations to find the "line of best fit", calculating the true state of the grid.
*   **Trust-Aware WLS (Our Contribution):** Our Twin reads the Trust Engine's scores. If a sensor has a low trust score, the Twin mathematically increases that sensor's "variance," forcing the WLS algorithm to ignore it. If the score is below 0.3, the Twin completely throws the sensor out.
*   **How does it survive missing sensors?** Because of physical redundancy. Even if we completely isolate Bus 2's voltage sensor, the Twin can look at the power flowing from Bus 1 and Bus 3, and *reverse-engineer* exactly what Bus 2's voltage must physically be. This is called **Cyber-Physical Resilience**.

---

## 8. The Pipeline: Secure Digital Twin Orchestrator
The `SecureDigitalTwinOrchestrator` runs the master loop every single second (timestep). The loop is strictly ordered:
1.  **Step Grid:** Move the physical simulation forward.
2.  **Read Sensors:** Add natural noise.
3.  **Inject Attacks:** The Attack Simulator corrupts the data if an attack is active.
4.  **Calculate Residuals:** The Twin checks if the attacked data breaks the laws of physics.
5.  **AI Detection:** The AI analyzes the features and flags anomalies.
6.  **Trust Update:** The Trust Engine lowers or raises scores.
7.  **Twin Recovery:** The Twin runs WLS State Estimation, isolating the lying sensors and reconstructing the true physical state.

---

## 9. Verification & Workflow Summary
To verify system resilience, [`scripts/final_demo.py`](../scripts/final_demo.py) and the live dashboard compare raw compromised telemetry and baseline WLS estimation against the Trust-Aware Digital Twin:
*   **Baseline Twin:** Runs standard WLS without trust isolation.
*   **Proposed Twin:** Runs our Trust-Aware framework.
*   **Metric:** We measure the **Root Mean Square Error (RMSE)**. The lower the RMSE, the closer the twin is to the true ground truth. The dashboard live-plots both Raw SCADA RMSE and Twin Reconstructed RMSE to visually prove that our Twin maintains near-zero error even while under heavy attack and restores cleanly during recovery.

---

## 10. The Live Demonstration Dashboard
The light-theme `dash` application brings the entire autonomous defense workflow to life visually:
*   **Autonomous Lifecycle:** Starts healthy (Green), automatically detects any triggered attack (Red), runs threat analysis and trust isolation, executes smooth multi-stage recovery (Amber progress bar), and restores cleanly back to healthy operation (Green).
*   **Interactive Scenario Controls:** Click any of the 5 attack scenarios (`Voltage FDI`, `Power FDI`, `DoS Dropout`, `Replay Attack`, `Command Spoofing`) to trigger detection and autonomous recovery.
*   **Live Proof:** Observers can watch compromised readings diverge, see normalized Kirchhoff residuals cross the threshold, watch sensor trust scores drop below `0.3` and climb back to `1.0`, and verify that the Digital Twin's WLS estimate tracks ground truth throughout.
