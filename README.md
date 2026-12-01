# Secure Digital Twin Framework for Smart Power Grid

## Overview
This repository contains a research-grade implementation of a Trust-Aware Secure Digital Twin Framework for Cyber-Physical Power Systems. The framework is designed to protect smart grids against False Data Injection (FDI), Denial of Service (DoS), and Command Injection attacks. 

By integrating an AI-driven intrusion detection system with a dynamic Trust Engine, the framework securely reconstructs the true state of the power grid even when a subset of sensors is compromised. It ensures cyber-resilience rather than mere anomaly detection.

## Architecture
The framework operates in a continuous cyber-physical loop orchestrated by the `SecureDigitalTwinOrchestrator`:
1. **Grid Simulation**: A physical power flow model (using `pandapower`) simulates a dynamic transmission network (IEEE 14-bus system).
2. **Sensor Layer**: Translates the true grid state into noisy sensor telemetry.
3. **Attack Simulator**: Injects configurable, timestamped attack vectors (FDI, DoS, Replay) into the data streams.
4. **AI Detection Layer**: Extracts spatio-temporal features and physical residuals to flag anomalies.
5. **Trust Engine**: Maintains a continuous Trust Score [0, 1] for every sensor node. Trust is decayed upon AI suspicion and recovered during normal operation.
6. **Recovery & State Estimation (Digital Twin)**: A Weighted Least Squares (WLS) state estimator dynamic incorporates Trust Scores. Suspicious sensors are down-weighted, and critical sensors are entirely isolated. Topological observability is maintained via redundant line flow measurements, allowing the grid to safely operate through the attack.

## Installation
The project uses `pyproject.toml` for dependency management.

```bash
# Clone the repository
# Navigate to the root directory
cd Secure-Digital-Twin

# Install dependencies (requires Python 3.12+)
pip install -e .[dev]
```

## Usage
The repository includes a `Makefile` for streamlined execution.

### Run the Core Simulation
To execute a standard 20-step simulation through the orchestrator:
```bash
make run
```

### Run the Live Interactive Dashboard
The highlight of this project is the live, real-time web dashboard that visualizes the cyber-physical resilience mathematically.
```bash
python -m sgt.dashboard.app
```
Then open your browser to `http://localhost:8050/`. The dashboard features manual injection buttons for FDI and DoS attacks.

### Demonstration Scripts for Presentations
Dedicated lightweight scripts are provided for proving the foundational logic during presentations:
```bash
python scripts/demo1.py # Proves the Grid Simulation and Cyber-Attacks
python scripts/demo2.py # Proves the AI Detection and Trust Engine logic
```

### Run the Evaluation Benchmark (Ablation Study)
An evaluation suite is provided to compare the baseline WLS State Estimator against the proposed Trust-Aware architecture. 
```bash
make evaluate
```
This script executes a long-running scenario encompassing FDI, DoS, and Replay attacks, computing the Root Mean Square Error (RMSE) for both configurations. Results are saved in `experiments/results/`.

### Run Tests and Quality Checks
Production quality is enforced via strict linting (`ruff`), type-checking (`mypy`), and unit tests (`pytest`).
```bash
make test
make lint
```

## Documentation & Presentation Guides
Comprehensive architectural and presentation documentation is available in the `docs/` directory:

**For Presentation & Teachers:**
- `comprehensive_project_guide.md`: A complete, exhaustive master guide explaining every algorithm and component in plain language.
- `grid_explanation.md`: A breakdown of the simulated grid topology (buses, loads, lines) with an included image map.
- `meeting1_presentation.md`: Slide deck for Meeting 1 (Phases 1-3: Grid & Threat Model).
- `meeting2_presentation.md`: Slide deck for Meeting 2 (Phases 4-6: AI & Trust Engine).
- `meeting3_presentation.md`: Slide deck for Meeting 3 (Phases 7-10: Cyber-Physical Resilience & Dashboard).

**Core Technical Architecture:**
- `architecture.md`: Core component design and interaction.
- `threat_model.md`: Cyber-physical attack vectors addressed by the framework.
- `trust_model.md`: The mathematical foundations of the Trust Engine and recovery actuation.
- `integration_architecture.md`: Flow of data through the orchestrator.

## Academic / Research Note
This framework demonstrates the resilience benefits of isolating compromised telemetry data from standard Weighted Least Squares (WLS) estimators. While WLS natively rejects non-stealthy gross errors, the explicit isolation performed by the Trust Engine guarantees safety against theoretically perfect stealthy FDI attacks (where $z_a = z + Hc$) that would otherwise entirely compromise the physical estimation.

## License
MIT License.

