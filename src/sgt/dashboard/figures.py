from typing import Any

import numpy as np

from .controller import DashboardSnapshot

GREEN = "#16a34a"
GREEN_DARK = "#15803d"
BLUE = "#2563eb"
TEAL = "#0284c7"
RED = "#dc2626"
AMBER = "#d97706"
INDIGO = "#6366f1"
SLATE = "#334155"
GRID_LINE = "#e2e8f0"

BASE_LAYOUT: dict[str, Any] = {
    "template": "plotly_white",
    "paper_bgcolor": "#ffffff",
    "plot_bgcolor": "#ffffff",
    "margin": {"l": 48, "r": 18, "t": 44, "b": 74},
    "font": {"color": SLATE, "family": "Inter, -apple-system, sans-serif", "size": 11},
    "legend": {
        "orientation": "h",
        "yanchor": "top",
        "y": -0.27,
        "xanchor": "center",
        "x": 0.5,
        "font": {"size": 10, "color": "#475569"},
    },
}


def _build_figure(
    data: list[dict[str, Any]],
    title: str,
    xaxis: dict[str, Any],
    yaxis: dict[str, Any],
    shapes: list[dict[str, Any]] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    layout: dict[str, Any] = {
        **BASE_LAYOUT,
        "title": {
            "text": f"<b>{title}</b>",
            "x": 0.01,
            "y": 0.96,
            "xanchor": "left",
            "yanchor": "top",
            "font": {"size": 12.5, "color": "#0f172a"},
        },
        "xaxis": {"gridcolor": GRID_LINE, "zerolinecolor": GRID_LINE, **xaxis},
        "yaxis": {"gridcolor": GRID_LINE, "zerolinecolor": GRID_LINE, **yaxis},
        **extra,
    }
    if shapes:
        layout["shapes"] = shapes
    return {"data": data, "layout": layout}


def build_voltage_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot true bus voltages, authentic vs attacked SCADA measurements, and Twin WLS estimate."""
    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    raw_v = snap.perceived_state["bus_vm_pu"]
    safe_v = np.nan_to_num(raw_v, nan=0.0)
    flagged = {
        i
        for i in buses
        if snap.v_residual[i] > 0.05
        or np.isnan(raw_v[i])
        or (snap.bus_suspicion[i] > 0.5 and snap.v_residual[i] > 0.02)
    }
    clean_buses = [i for i in buses if i not in flagged]
    attacked_buses = [i for i in buses if i in flagged]

    traces: list[dict[str, Any]] = [
        {
            "type": "scatter",
            "x": buses + buses[::-1],
            "y": [1.05] * 14 + [0.95] * 14,
            "fill": "toself",
            "fillcolor": "rgba(22, 163, 74, 0.07)",
            "line": {"color": "rgba(255,255,255,0)"},
            "hoverinfo": "skip",
            "name": "±5% Nominal Band",
        },
        {
            "type": "scatter",
            "x": buses,
            "y": snap.true_state["bus_vm_pu"].tolist(),
            "mode": "lines+markers",
            "name": "True Voltage (pu)",
            "line": {"color": GREEN, "width": 2.4},
            "marker": {"size": 5},
        },
    ]
    if clean_buses:
        traces.append(
            {
                "type": "scatter",
                "x": clean_buses,
                "y": [float(safe_v[i]) for i in clean_buses],
                "mode": "markers",
                "name": "Authentic SCADA",
                "marker": {"color": BLUE, "size": 7, "symbol": "circle"},
            }
        )
    if attacked_buses:
        traces.append(
            {
                "type": "scatter",
                "x": attacked_buses,
                "y": [float(safe_v[i]) for i in attacked_buses],
                "mode": "markers",
                "name": "Compromised Telemetry",
                "marker": {"color": RED, "size": 12, "symbol": "x", "line": {"width": 2.5}},
            }
        )
    traces.append(
        {
            "type": "scatter",
            "x": buses,
            "y": snap.est_state["bus_vm_pu"].tolist(),
            "mode": "lines+markers",
            "name": "Twin WLS Estimate",
            "line": {"color": TEAL, "dash": "dash", "width": 2.2},
            "marker": {"size": 5, "symbol": "circle-open"},
        }
    )

    y_max = max(1.25, float(np.max(safe_v)) * 1.1)
    y_min = min(0.75, float(np.min(safe_v)) - 0.05)
    return _build_figure(
        traces,
        "Bus Voltage Profile (pu)",
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Voltage (p.u.)", "range": [y_min, y_max]},
    )


def build_power_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot active/reactive bus power injections with anomaly markers and Twin reconstruction."""
    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    true_p = snap.true_state["bus_p_mw"]
    raw_p = snap.perceived_state.get("bus_p_mw", np.zeros(14))
    safe_p = np.nan_to_num(raw_p, nan=0.0)
    true_q = snap.true_state["bus_q_mvar"]
    p_scale = np.maximum(np.abs(snap.est_state["bus_p_mw"]), 35.0)
    p_rel = snap.p_residual / p_scale

    clean_buses = [i for i in buses if p_rel[i] <= 0.25 and not np.isnan(raw_p[i])]
    attacked_buses = [i for i in buses if p_rel[i] > 0.25 or np.isnan(raw_p[i])]

    traces: list[dict[str, Any]] = [
        {
            "type": "scatter",
            "x": buses,
            "y": true_p.tolist(),
            "mode": "lines+markers",
            "name": "True Active (MW)",
            "line": {"color": GREEN, "width": 2.4},
            "marker": {"size": 5},
        }
    ]
    if clean_buses:
        traces.append(
            {
                "type": "scatter",
                "x": clean_buses,
                "y": [float(safe_p[i]) for i in clean_buses],
                "mode": "markers",
                "name": "Authentic Power (MW)",
                "marker": {"color": BLUE, "size": 7, "symbol": "circle"},
            }
        )
    if attacked_buses:
        traces.append(
            {
                "type": "scatter",
                "x": attacked_buses,
                "y": [float(safe_p[i]) for i in attacked_buses],
                "mode": "markers",
                "name": "Compromised Power (MW)",
                "marker": {"color": RED, "size": 11, "symbol": "triangle-up"},
            }
        )
    traces.extend(
        [
            {
                "type": "scatter",
                "x": buses,
                "y": snap.est_state["bus_p_mw"].tolist(),
                "mode": "lines+markers",
                "name": "Twin Est. (MW)",
                "line": {"color": TEAL, "dash": "dot", "width": 2.2},
            },
            {
                "type": "bar",
                "x": buses,
                "y": true_q.tolist(),
                "name": "Reactive (MVAr)",
                "marker": {"color": "rgba(99, 102, 241, 0.18)", "line": {"color": INDIGO, "width": 1}},
            },
        ]
    )

    y_max = max(120.0, float(np.max(safe_p)) * 1.15)
    y_min = min(-280.0, float(np.min(safe_p)) * 1.15)
    return _build_figure(
        traces,
        "Bus Power Injections (MW & MVAr)",
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Power (MW / MVAr)", "range": [y_min, y_max]},
        barmode="overlay",
    )


def build_line_flow_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot perceived line active power flows against Twin-reconstructed line flows."""
    perceived_flow = np.abs(snap.perceived_state.get("line_p_mw", np.zeros(15)))
    twin_flow = np.abs(snap.est_state.get("line_p_mw", np.zeros(15)))
    line_names = [f"L{i}" for i in range(len(perceived_flow))]

    colors = [
        RED if snap.line_trust[i] < 0.3 else AMBER if snap.line_trust[i] < 0.7 else "#10b981"
        for i in range(len(perceived_flow))
    ]

    traces: list[dict[str, Any]] = [
        {
            "type": "bar",
            "x": line_names,
            "y": perceived_flow.tolist(),
            "marker": {"color": colors},
            "name": "SCADA Flow (MW)",
            "hovertext": [
                f"Line {i}: SCADA {perceived_flow[i]:.1f} MW | Twin {twin_flow[i]:.1f} MW"
                for i in range(len(perceived_flow))
            ],
            "hoverinfo": "text",
        },
        {
            "type": "scatter",
            "x": line_names,
            "y": twin_flow.tolist(),
            "mode": "markers",
            "name": "Twin Reconstructed (MW)",
            "marker": {"color": BLUE, "size": 8, "symbol": "diamond"},
        },
    ]
    y_max = max(180.0, float(np.max(np.maximum(perceived_flow, twin_flow))) * 1.15)
    return _build_figure(
        traces,
        "Transmission Line Power Flows (MW)",
        xaxis={"title": "Transmission Lines (IEEE 14)", "tickfont": {"size": 9.5}},
        yaxis={"title": "Active Power Flow |P| (MW)", "range": [0, y_max]},
    )


def build_trust_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot dynamic per-bus trust scores with isolation and down-weight thresholds."""
    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    colors = [
        GREEN if s >= 0.7 else AMBER if s >= 0.3 else RED
        for s in snap.bus_trust
    ]
    labels = [
        "TRUSTED" if s >= 0.7 else "DOWN-WEIGHTED" if s >= 0.3 else "ISOLATED"
        for s in snap.bus_trust
    ]

    traces: list[dict[str, Any]] = [
        {
            "type": "bar",
            "x": buses,
            "y": snap.bus_trust.tolist(),
            "marker": {"color": colors},
            "name": "Bus Trust [0, 1]",
            "hovertext": [
                f"Bus {i}: Trust = {snap.bus_trust[i]:.2f} ({labels[i]})"
                for i in buses
            ],
            "hoverinfo": "text",
        },
        {
            "type": "scatter",
            "x": [-0.5, 13.5],
            "y": [0.7, 0.7],
            "mode": "lines",
            "name": "Down-weight (0.7)",
            "line": {"color": AMBER, "width": 1.3, "dash": "dash"},
        },
        {
            "type": "scatter",
            "x": [-0.5, 13.5],
            "y": [0.3, 0.3],
            "mode": "lines",
            "name": "Isolate (0.3)",
            "line": {"color": RED, "width": 1.3, "dash": "dash"},
        },
    ]

    isolated_lines = [i for i, val in enumerate(snap.line_trust) if val < 0.7]
    title = (
        f"Sensor Trust Scores [0, 1] · Line {', '.join(f'L{i}' for i in isolated_lines)} Isolated"
        if isolated_lines
        else "Sensor Trust Scores [0, 1]"
    )
    return _build_figure(
        traces,
        title,
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Trust Score", "range": [0, 1.15]},
    )


def build_residual_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot normalized Kirchhoff voltage and active power inconsistencies per bus."""
    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    p_scale = 0.25 * np.maximum(np.abs(snap.est_state["bus_p_mw"]), 35.0)
    v_norm = snap.v_residual / 0.05
    p_norm = snap.p_residual / p_scale

    traces: list[dict[str, Any]] = [
        {
            "type": "bar",
            "x": buses,
            "y": v_norm.tolist(),
            "marker": {"color": INDIGO},
            "name": "Voltage Residual (norm.)",
            "opacity": 0.88,
            "hovertext": [f"Bus {i}: |ΔV| = {snap.v_residual[i]:.4f} pu ({v_norm[i]:.2f}x)" for i in buses],
            "hoverinfo": "text",
        },
        {
            "type": "bar",
            "x": buses,
            "y": p_norm.tolist(),
            "marker": {"color": AMBER},
            "name": "Power Residual (norm.)",
            "opacity": 0.88,
            "hovertext": [f"Bus {i}: |ΔP| = {snap.p_residual[i]:.2f} MW ({p_norm[i]:.2f}x)" for i in buses],
            "hoverinfo": "text",
        },
        {
            "type": "scatter",
            "x": [-0.5, 13.5],
            "y": [1.0, 1.0],
            "mode": "lines",
            "name": "Anomaly Threshold (1.0)",
            "line": {"color": RED, "width": 1.3, "dash": "dash"},
        },
    ]
    max_norm = max(float(np.max(v_norm)), float(np.max(p_norm)))
    y_max = max(1.3, max_norm * 1.15)
    return _build_figure(
        traces,
        "Physical Consistency Residuals (Normalized to Threshold)",
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Normalized Residual", "range": [0, y_max]},
        barmode="group",
    )


def build_error_history_figure(snap: DashboardSnapshot) -> dict[str, Any]:
    """Plot composite SCADA telemetry distortion vs Digital Twin reconstruction error over time."""
    traces: list[dict[str, Any]] = [
        {
            "type": "scatter",
            "x": snap.history_time,
            "y": snap.history_scada_error,
            "mode": "lines+markers",
            "fill": "tozeroy",
            "fillcolor": "rgba(220, 38, 38, 0.10)",
            "line": {"color": RED, "width": 2.2},
            "marker": {"size": 3.5},
            "name": "Raw SCADA Error",
        },
        {
            "type": "scatter",
            "x": snap.history_time,
            "y": snap.history_twin_error,
            "mode": "lines+markers",
            "line": {"color": TEAL, "width": 2.4},
            "marker": {"size": 3.5},
            "name": "Digital Twin Error",
        },
    ]
    max_hist = max(snap.history_scada_error) if snap.history_scada_error else 0.05
    y_max = max(0.1, float(max_hist) * 1.25)
    return _build_figure(
        traces,
        "SCADA Telemetry vs. Digital Twin Error (Composite RMSE)",
        xaxis={
            "title": "Simulation Timestep",
            "range": [max(0, snap.time_step - 60), max(60, snap.time_step)],
        },
        yaxis={"title": "Normalized Error", "range": [0, y_max]},
    )
