# System Architecture

## Overview
The Secure Digital Twin framework is designed to ingest data from physical grid simulations, evaluate sensor trustworthiness in real-time, and maintain accurate state estimation even under cyber-physical attacks. The architecture is modular and pipeline-driven.

## Grid and Physical Layer
The physical layer is simulated to represent generation, transmission, and distribution assets.
*   **Generation and Transmission**: Modeled using IEEE standard bus systems (14, 39, and 118 buses). High-voltage lines, generators, and transformers are simulated with continuous AC power flow equations.
*   **Distribution and Substations**: Substation topologies are mapped to aggregate loads and localized sensor networks. Time-varying load profiles introduce stochastic demand noise to emulate real-world grid dynamics.

## Sensor Layer
Grid observability is achieved through simulated monitoring devices.
*   **SCADA Systems**: Provide steady-state voltage, current, and active/reactive power measurements at a lower polling rate (e.g., every 2-4 seconds).
*   **PMUs (Phasor Measurement Units)**: Supply high-resolution, GPS-synchronized voltage and current phasors (magnitudes and angles) at high frequencies (e.g., 30-60 Hz).
*   **Smart Meters**: Aggregate distribution-level load data, featuring higher latency and lower reporting frequencies.
*   **Communication Protocols**: IEC 61850 and DNP3 properties are abstracted to model network latency, packet loss, and communication bottlenecks.

## Digital Twin and State Estimation Core
The core twin maintains the logical representation of the physical grid.
*   **Data Synchronization**: Aligns asynchronous data streams from SCADA, PMUs, and Smart Meters into discrete time steps.
*   **State Estimation**: Utilizes Weighted Least Squares (WLS) to compute the most likely state (bus voltage magnitudes and angles) based on the current sensor data and the static grid model.
*   **Residual Computation**: Differences between estimated states and raw measurements are calculated as baseline physics-based features.

## Security and Trust Layer
This layer forms the novel contribution of the architecture.
*   **AI Detection Modules**: An ensemble of machine learning models (Autoencoders, LSTMs, XGBoost, Isolation Forests) analyzes time-series sensor data and state estimation residuals to flag anomalies.
*   **Trust Engine**: Each sensor is assigned a dynamic trust score $\in [0, 1]$. Scores are updated per time step based on AI detector confidence, temporal consistency, spatial (neighbor) agreement, and historical reliability.

## Recovery and Decision Engine
Operations continue despite sensor compromise.
*   **Sensor Isolation**: Measurements from sensors whose trust scores fall below a critical threshold are explicitly removed from the active state estimation matrix.
*   **State Reconstruction**: Missing data is estimated using trusted neighbor sensors, historical trends, and physics-based models to ensure the system remains mathematically observable.
