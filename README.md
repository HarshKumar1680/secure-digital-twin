# Trust-Aware Secure Digital Twin for Smart Power Grid

## Overview
This repository implements a focused, presentation-ready **Trust-Aware Secure Digital Twin** for Cyber-Physical Power Systems (IEEE 14-bus AC grid). It protects grid state estimation against False Data Injection (FDI), Denial of Service (DoS), Replay, and Command Spoofing attacks through automatic detection, dynamic trust scoring, and Trust-Weighted WLS recovery.

## Live Demo

[![Live on Render](https://img.shields.io/badge/Live%20Demo-Render-46E3B7?style=for-the-badge&logo=render&logoColor=white)](https://secure-digital-twin.onrender.com)

**Launch the Live SCADA Dashboard:** [https://secure-digital-twin.onrender.com](https://secure-digital-twin.onrender.com)

> **Note:** Hosted on Render's free tier — the service spins down after inactivity, so initial load may take **30–50 seconds** to wake up.

## Dashboard Preview

### Grid Overview, Attack Simulation & Defense Lifecycle
![Grid Overview, Attack Simulation & Defense Lifecycle](assets/dashboard-overview.png)
*Interactive IEEE 14-bus grid topology health map, cyber-attack simulation & intensity controls, reactive KPIs, the 5-step autonomous defense lifecycle strip, and the live SOC security event log.*

### Transmission Line Power Flows, Sensor Trust Scores & Residual Diagnostics
![Transmission Line Power Flows, Sensor Trust Scores & Residual Diagnostics](assets/dashboard-telemetry.png)
*Real-time transmission line power flows, per-bus sensor trust scores, Kirchhoff physical consistency residuals, and SCADA vs. Digital Twin composite RMSE comparisons.*

## Core Architecture
The framework executes a closed-loop pipeline via `SecureDigitalTwinOrchestrator` and the live dashboard `DashboardController`:
1. **Grid Simulation (`pandapower`)**: Solves non-linear AC power flow on the IEEE 14-bus transmission network.
2. **Sensor Layer**: Converts true physical states into noisy PMU/RTU telemetry.
3. **Cyber-Attack Simulator**: Injects configurable FDI, DoS, Replay, and Command Spoofing vectors.
4. **Automatic Detection Layer**: Combines spatio-temporal features (`FeatureExtractor`), an unsupervised Isolation Forest (`IsoForestDetector`), and Kirchhoff physical consistency checks.
5. **Dynamic Trust Engine**: Assigns each sensor a continuous trust score `[0, 1]` with asymmetric 4:1 decay/recovery hysteresis.
6. **Trust-Weighted Digital Twin**: Down-weights suspicious sensors (`0.3 <= trust < 0.7`) and isolates compromised sensors (`trust < 0.3`), reconstructing the true state via redundant transmission line flows.

## Installation
Requires Python `3.11+`:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Running the Project

### 1. Final Demo Dashboard (Primary)
Launch the minimal light-theme SCADA operations dashboard on `http://127.0.0.1:8050/`:
```powershell
.\.venv\Scripts\python.exe -m sgt.dashboard.app
```
Inside the dashboard:
- **System starts healthy** with a **Green** status indicator (`Healthy · Normal Operation`).
- Click any cyber-attack button (`Voltage FDI`, `Power FDI`, `DoS Dropout`, `Replay Attack`, `Command Spoofing`) to simulate an attack.
- The dashboard **automatically detects** the compromise (**Red** status indicator: `Attack Detected` → `Threat Analysis`), runs **autonomous multi-stage recovery** (**Yellow** status indicator: `Recovery in Progress` with smooth progress bar and rising sensor trust scores), and automatically transitions through `Recovery Completed` back to **Green** (`Healthy · State Restored`).

### 2. Workflow Explanation Demo (CLI)
Run the concise step-by-step terminal demonstration of the complete lifecycle:
```powershell
.\.venv\Scripts\python.exe scripts/final_demo.py
```

### 3. Core CLI Pipeline
Run the standalone orchestrator simulation:
```powershell
.\.venv\Scripts\python.exe -m sgt.main --steps 20
```

### 4. Tests & Quality Checks
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy src/ scripts/ tests/
```

*(Tip: If you activate the virtual environment first via `.\.venv\Scripts\Activate.ps1`, you can also use `python`, `pytest`, `ruff`, and `mypy` directly.)*

## Deployment (Render)
The repository includes [render.yaml](render.yaml) and [requirements.txt](requirements.txt) for deploying the live dashboard to Render:

1. Push your repository to GitHub (`git add . && git commit -m "Prepare Render deployment" && git push`).
2. On [Render](https://render.com), choose **New → Blueprint** and connect your GitHub repository (Render automatically reads `render.yaml`), **or** choose **New → Web Service** with:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install ".[deploy]"`
   - **Start Command**: `gunicorn sgt.dashboard.app:server --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120`
   - **Health Check Path**: `/healthz`
3. Wait for the build to complete and open your `.onrender.com` URL. *(Single-worker `--workers 1 --threads 4` keeps the in-memory `DashboardController` simulation consistent across browser requests.)*

## Documentation
See [docs/final_presentation.md](docs/final_presentation.md) and [docs/comprehensive_project_guide.md](docs/comprehensive_project_guide.md) for the complete architecture, threat models, and mathematical formulation.

## License
MIT License.
