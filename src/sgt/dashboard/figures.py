from typing import Any

import numpy as np

from .controller import DashboardSnapshot

# Schematic coordinates for the 14 IEEE buses (HV transmission at bottom, LV/dist at top).
BUS_POSITIONS: dict[int, tuple[float, float]] = {
    0: (0.4, 2.0),
    1: (1.5, 0.8),
    2: (3.4, 0.6),
    3: (3.6, 2.3),
    4: (1.9, 2.8),
    5: (2.0, 4.4),
    6: (4.9, 3.2),
    7: (6.0, 2.1),
    8: (5.0, 4.6),
    9: (4.1, 5.7),
    10: (2.7, 5.6),
    11: (1.0, 5.4),
    12: (2.1, 6.4),
    13: (4.9, 6.5),
}

BUS_ROLES: dict[int, str] = {
    0: "Slack Gen",
    1: "PV Gen",
    2: "PV Gen / Load",
    3: "Load",
    4: "Load",
    5: "PV Gen / Load",
    6: "Tie Bus",
    7: "PV Condenser",
    8: "Shunt / Load",
    9: "Load",
    10: "Load",
    11: "Load",
    12: "Load",
    13: "Load",
}

IEEE14_LINES: list[tuple[int, int]] = [
    (0, 1),
    (0, 4),
    (1, 2),
    (1, 3),
    (1, 4),
    (2, 3),
    (3, 4),
    (5, 10),
    (5, 11),
    (5, 12),
    (8, 9),
    (8, 13),
    (9, 10),
    (11, 12),
    (12, 13),
]

IEEE14_TRAFOS: list[tuple[int, int]] = [
    (3, 6),
    (3, 8),
    (4, 5),
    (6, 7),
    (6, 8),
]

THEME_PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "template": "plotly_dark",
        "bg": "#111827",
        "grid": "#1F2937",
        "title": "#F8FAFC",
        "text": "#CBD5E1",
        "legend": "#94A3B8",
        "green": "#10B981",
        "blue": "#38BDF8",
        "teal": "#06B6D4",
        "red": "#EF4444",
        "amber": "#F59E0B",
        "indigo": "#A78BFA",
        "edge": "#334155",
        "trafo": "#475569",
        "band": "rgba(16, 185, 129, 0.10)",
        "fill_err": "rgba(239, 68, 68, 0.14)",
        "bar_q": "rgba(167, 139, 250, 0.22)",
        "node_text": "#F8FAFC",
    },
    "light": {
        "template": "plotly_white",
        "bg": "#FFFFFF",
        "grid": "#E2E8F0",
        "title": "#0F172A",
        "text": "#334155",
        "legend": "#475569",
        "green": "#16A34A",
        "blue": "#2563EB",
        "teal": "#0284C7",
        "red": "#DC2626",
        "amber": "#D97706",
        "indigo": "#6366F1",
        "edge": "#94A3B8",
        "trafo": "#CBD5E1",
        "band": "rgba(22, 163, 74, 0.08)",
        "fill_err": "rgba(220, 38, 38, 0.10)",
        "bar_q": "rgba(99, 102, 241, 0.18)",
        "node_text": "#FFFFFF",
    },
}


def _palette(theme: str) -> dict[str, str]:
    return THEME_PALETTES["light"] if theme == "light" else THEME_PALETTES["dark"]


def _build_figure(
    data: list[dict[str, Any]],
    title: str,
    theme: str,
    xaxis: dict[str, Any],
    yaxis: dict[str, Any],
    bottom_margin: int = 86,
    legend_y: float = -0.32,
    **extra: Any,
) -> dict[str, Any]:
    pal = _palette(theme)
    xaxis_cfg: dict[str, Any] = {
        "gridcolor": pal["grid"],
        "zerolinecolor": pal["grid"],
        "automargin": True,
        **xaxis,
    }
    if "title" in xaxis_cfg and isinstance(xaxis_cfg["title"], str):
        xaxis_cfg["title"] = {"text": xaxis_cfg["title"], "standoff": 12}

    layout: dict[str, Any] = {
        "template": pal["template"],
        "paper_bgcolor": pal["bg"],
        "plot_bgcolor": pal["bg"],
        "margin": {"l": 50, "r": 18, "t": 44, "b": bottom_margin},
        "font": {"color": pal["text"], "family": "Inter, -apple-system, sans-serif", "size": 11},
        "legend": {
            "orientation": "h",
            "yanchor": "top",
            "y": legend_y,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 10, "color": pal["legend"]},
        },
        "title": {
            "text": f"<b>{title}</b>",
            "x": 0.01,
            "y": 0.96,
            "xanchor": "left",
            "yanchor": "top",
            "font": {"size": 12.5, "color": pal["title"]},
        },
        "xaxis": xaxis_cfg,
        "yaxis": {"gridcolor": pal["grid"], "zerolinecolor": pal["grid"], **yaxis},
        **extra,
    }
    return {"data": data, "layout": layout}


def build_topology_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Build interactive IEEE 14-bus network topology graph (14 buses, 15 lines, 5 trafos)."""
    pal = _palette(theme)
    raw_v = snap.perceived_state["bus_vm_pu"]
    safe_v = np.nan_to_num(raw_v, nan=0.0)
    raw_p = snap.perceived_state.get("bus_p_mw", np.zeros(14))
    safe_p = np.nan_to_num(raw_p, nan=0.0)
    line_flows = snap.est_state.get("line_p_mw", np.zeros(15))

    traces: list[dict[str, Any]] = []

    # 1. Transformer edges (5 branches)
    tx_x: list[float | None] = []
    tx_y: list[float | None] = []
    for u, v in IEEE14_TRAFOS:
        x0, y0 = BUS_POSITIONS[u]
        x1, y1 = BUS_POSITIONS[v]
        tx_x.extend([x0, x1, None])
        tx_y.extend([y0, y1, None])
    traces.append(
        {
            "type": "scatter",
            "x": tx_x,
            "y": tx_y,
            "mode": "lines",
            "line": {"color": pal["trafo"], "width": 1.6, "dash": "dot"},
            "hoverinfo": "skip",
            "name": "Transformers (5)",
        }
    )

    # 2. Healthy vs Compromised Line segments + midpoint flow tooltips (15 branches)
    healthy_x: list[float | None] = []
    healthy_y: list[float | None] = []
    degraded_x: list[float | None] = []
    degraded_y: list[float | None] = []
    isolated_x: list[float | None] = []
    isolated_y: list[float | None] = []

    mid_x: list[float] = []
    mid_y: list[float] = []
    mid_text: list[str] = []

    for idx, (u, v) in enumerate(IEEE14_LINES):
        x0, y0 = BUS_POSITIONS[u]
        x1, y1 = BUS_POSITIONS[v]
        lt = float(snap.line_trust[idx])
        bus_min = min(float(snap.bus_trust[u]), float(snap.bus_trust[v]))

        if lt < 0.3:
            isolated_x.extend([x0, x1, None])
            isolated_y.extend([y0, y1, None])
            status_lbl = "ISOLATED (Spoofed)"
        elif lt < 0.7 or bus_min < 0.3:
            degraded_x.extend([x0, x1, None])
            degraded_y.extend([y0, y1, None])
            status_lbl = "REROUTED / PROBATION"
        else:
            healthy_x.extend([x0, x1, None])
            healthy_y.extend([y0, y1, None])
            status_lbl = "NOMINAL"

        mid_x.append((x0 + x1) / 2.0)
        mid_y.append((y0 + y1) / 2.0)
        mid_text.append(
            f"Line L{idx} (Bus {u} ↔ Bus {v})<br>"
            f"Twin Flow: {abs(float(line_flows[idx])):.1f} MW<br>"
            f"Status: {status_lbl}"
        )

    if healthy_x:
        traces.append(
            {
                "type": "scatter",
                "x": healthy_x,
                "y": healthy_y,
                "mode": "lines",
                "line": {"color": pal["edge"], "width": 2.2},
                "hoverinfo": "skip",
                "name": "Healthy Lines",
            }
        )
    if degraded_x:
        traces.append(
            {
                "type": "scatter",
                "x": degraded_x,
                "y": degraded_y,
                "mode": "lines",
                "line": {"color": pal["amber"], "width": 2.8},
                "hoverinfo": "skip",
                "name": "Probation Link",
            }
        )
    if isolated_x:
        traces.append(
            {
                "type": "scatter",
                "x": isolated_x,
                "y": isolated_y,
                "mode": "lines",
                "line": {"color": pal["red"], "width": 3.4, "dash": "dash"},
                "hoverinfo": "skip",
                "name": "Spoofed / Isolated Line",
            }
        )

    traces.append(
        {
            "type": "scatter",
            "x": mid_x,
            "y": mid_y,
            "mode": "markers",
            "marker": {"size": 8, "color": "rgba(0,0,0,0)"},
            "hovertext": mid_text,
            "hoverinfo": "text",
            "showlegend": False,
        }
    )

    # 3. Bus Nodes (14 buses) colored dynamically by trust & anomaly status
    node_x = [BUS_POSITIONS[i][0] for i in range(14)]
    node_y = [BUS_POSITIONS[i][1] for i in range(14)]
    node_colors: list[str] = []
    node_sizes: list[int] = []
    node_hover: list[str] = []

    for i in range(14):
        trust = float(snap.bus_trust[i])
        susp = float(snap.bus_suspicion[i])
        true_v = float(snap.true_state["bus_vm_pu"][i])
        est_v = float(snap.est_state["bus_vm_pu"][i])
        scada_v_str = "NaN (DoS)" if np.isnan(raw_v[i]) else f"{safe_v[i]:.3f} pu"
        scada_p_str = "NaN (DoS)" if np.isnan(raw_p[i]) else f"{safe_p[i]:.1f} MW"

        if trust < 0.3 or susp > 0.5:
            node_colors.append(pal["red"])
            node_sizes.append(27)
            status = "ISOLATED / UNDER ATTACK" if trust < 0.3 else "ANOMALY FLAGGED"
        elif trust < 0.7:
            node_colors.append(pal["amber"])
            node_sizes.append(25)
            status = "DOWN-WEIGHTED"
        else:
            node_colors.append(pal["green"])
            node_sizes.append(23)
            status = "TRUSTED"

        node_hover.append(
            f"<b>Bus {i} ({BUS_ROLES[i]})</b><br>"
            f"Status: {status}<br>"
            f"Trust Score: {trust:.2f}<br>"
            f"Twin Est. Voltage: {est_v:.3f} pu (True: {true_v:.3f} pu)<br>"
            f"SCADA Telemetry: {scada_v_str} | {scada_p_str}"
        )

    traces.append(
        {
            "type": "scatter",
            "x": node_x,
            "y": node_y,
            "mode": "markers+text",
            "text": [f"{i}" for i in range(14)],
            "textposition": "middle center",
            "textfont": {"color": pal["node_text"], "size": 10, "family": "Inter, sans-serif"},
            "marker": {
                "size": node_sizes,
                "color": node_colors,
                "line": {"color": pal["bg"], "width": 2},
            },
            "hovertext": node_hover,
            "hoverinfo": "text",
            "name": "Substations (14 Buses)",
        }
    )

    return _build_figure(
        traces,
        "IEEE 14-Bus Grid Topology (20 Branches)",
        theme,
        xaxis={"showgrid": False, "zeroline": False, "showticklabels": False, "range": [-0.2, 6.6]},
        yaxis={"showgrid": False, "zeroline": False, "showticklabels": False, "range": [0.0, 7.1]},
        bottom_margin=52,
        legend_y=-0.06,
        hovermode="closest",
    )


def build_voltage_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot true bus voltages, authentic vs attacked SCADA measurements, and Twin WLS estimate."""
    pal = _palette(theme)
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
            "fillcolor": pal["band"],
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
            "line": {"color": pal["green"], "width": 2.4},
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
                "marker": {"color": pal["blue"], "size": 7, "symbol": "circle"},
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
                "marker": {"color": pal["red"], "size": 12, "symbol": "x", "line": {"width": 2.5}},
            }
        )
    traces.append(
        {
            "type": "scatter",
            "x": buses,
            "y": snap.est_state["bus_vm_pu"].tolist(),
            "mode": "lines+markers",
            "name": "Twin WLS Estimate",
            "line": {"color": pal["teal"], "dash": "dash", "width": 2.2},
            "marker": {"size": 5, "symbol": "circle-open"},
        }
    )

    y_max = max(1.25, float(np.max(safe_v)) * 1.1)
    y_min = min(0.75, float(np.min(safe_v)) - 0.05)
    return _build_figure(
        traces,
        "Bus Voltage Profile (pu)",
        theme,
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Voltage (p.u.)", "range": [y_min, y_max]},
    )


def build_power_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot active/reactive bus power injections with anomaly markers and Twin reconstruction."""
    pal = _palette(theme)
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
            "line": {"color": pal["green"], "width": 2.4},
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
                "marker": {"color": pal["blue"], "size": 7, "symbol": "circle"},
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
                "marker": {"color": pal["red"], "size": 11, "symbol": "triangle-up"},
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
                "line": {"color": pal["teal"], "dash": "dot", "width": 2.2},
            },
            {
                "type": "bar",
                "x": buses,
                "y": true_q.tolist(),
                "name": "Reactive (MVAr)",
                "marker": {"color": pal["bar_q"], "line": {"color": pal["indigo"], "width": 1}},
            },
        ]
    )

    y_max = max(120.0, float(np.max(safe_p)) * 1.15)
    y_min = min(-280.0, float(np.min(safe_p)) * 1.15)
    return _build_figure(
        traces,
        "Bus Power Injections (MW & MVAr)",
        theme,
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Power (MW / MVAr)", "range": [y_min, y_max]},
        barmode="overlay",
    )


def build_line_flow_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot perceived line active power flows against Twin-reconstructed line flows."""
    pal = _palette(theme)
    perceived_flow = np.abs(snap.perceived_state.get("line_p_mw", np.zeros(15)))
    twin_flow = np.abs(snap.est_state.get("line_p_mw", np.zeros(15)))
    line_names = [f"L{i}" for i in range(len(perceived_flow))]

    colors = [
        pal["red"] if snap.line_trust[i] < 0.3 else pal["amber"] if snap.line_trust[i] < 0.7 else pal["green"]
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
            "marker": {"color": pal["blue"], "size": 8, "symbol": "diamond"},
        },
    ]
    y_max = max(180.0, float(np.max(np.maximum(perceived_flow, twin_flow))) * 1.15)
    return _build_figure(
        traces,
        "Transmission Line Power Flows (MW)",
        theme,
        xaxis={"title": "Transmission Lines (IEEE 14)", "tickfont": {"size": 9.5}},
        yaxis={"title": "Active Power Flow |P| (MW)", "range": [0, y_max]},
        bottom_margin=92,
        legend_y=-0.35,
    )


def build_trust_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot dynamic per-bus trust scores with isolation and down-weight thresholds."""
    pal = _palette(theme)
    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    colors = [
        pal["green"] if s >= 0.7 else pal["amber"] if s >= 0.3 else pal["red"]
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
            "line": {"color": pal["amber"], "width": 1.3, "dash": "dash"},
        },
        {
            "type": "scatter",
            "x": [-0.5, 13.5],
            "y": [0.3, 0.3],
            "mode": "lines",
            "name": "Isolate (0.3)",
            "line": {"color": pal["red"], "width": 1.3, "dash": "dash"},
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
        theme,
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Trust Score", "range": [0, 1.15]},
    )


def build_residual_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot normalized Kirchhoff voltage and active power inconsistencies per bus."""
    pal = _palette(theme)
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
            "marker": {"color": pal["indigo"]},
            "name": "Voltage Residual (norm.)",
            "opacity": 0.9,
            "hovertext": [f"Bus {i}: |ΔV| = {snap.v_residual[i]:.4f} pu ({v_norm[i]:.2f}x)" for i in buses],
            "hoverinfo": "text",
        },
        {
            "type": "bar",
            "x": buses,
            "y": p_norm.tolist(),
            "marker": {"color": pal["amber"]},
            "name": "Power Residual (norm.)",
            "opacity": 0.9,
            "hovertext": [f"Bus {i}: |ΔP| = {snap.p_residual[i]:.2f} MW ({p_norm[i]:.2f}x)" for i in buses],
            "hoverinfo": "text",
        },
        {
            "type": "scatter",
            "x": [-0.5, 13.5],
            "y": [1.0, 1.0],
            "mode": "lines",
            "name": "Anomaly Threshold (1.0)",
            "line": {"color": pal["red"], "width": 1.3, "dash": "dash"},
        },
    ]
    max_norm = max(float(np.max(v_norm)), float(np.max(p_norm)))
    y_max = max(1.3, max_norm * 1.15)
    return _build_figure(
        traces,
        "Physical Consistency Residuals (Normalized to Threshold)",
        theme,
        xaxis={"tickvals": buses, "ticktext": bus_labels},
        yaxis={"title": "Normalized Residual", "range": [0, y_max]},
        barmode="group",
    )


def build_error_history_figure(snap: DashboardSnapshot, theme: str = "dark") -> dict[str, Any]:
    """Plot composite SCADA telemetry distortion vs Digital Twin reconstruction error over time."""
    pal = _palette(theme)
    traces: list[dict[str, Any]] = [
        {
            "type": "scatter",
            "x": snap.history_time,
            "y": snap.history_scada_error,
            "mode": "lines+markers",
            "fill": "tozeroy",
            "fillcolor": pal["fill_err"],
            "line": {"color": pal["red"], "width": 2.2},
            "marker": {"size": 4},
            "name": "Raw SCADA Error",
        },
        {
            "type": "scatter",
            "x": snap.history_time,
            "y": snap.history_twin_error,
            "mode": "lines+markers",
            "line": {"color": pal["teal"], "width": 2.4},
            "marker": {"size": 4},
            "name": "Digital Twin Error",
        },
    ]
    max_hist = max(snap.history_scada_error) if snap.history_scada_error else 0.02
    y_max = max(0.05, float(max_hist) * 1.25)
    x_min = snap.history_time[0] if snap.history_time else 1
    x_max = max(x_min + 20, snap.time_step + 2)
    return _build_figure(
        traces,
        "SCADA Telemetry vs. Digital Twin Error (Composite RMSE)",
        theme,
        xaxis={"title": "Simulation Timestep", "range": [x_min, x_max]},
        yaxis={"title": "Normalized Error", "range": [0, y_max]},
        bottom_margin=92,
        legend_y=-0.35,
    )
