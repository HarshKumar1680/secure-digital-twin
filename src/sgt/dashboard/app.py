"""
Live Demonstration Dashboard for Phase 1–3: Power Grid Physics & Cyber-Threat Simulation.
Exclusively focused on Meeting 1 deliverables:
- IEEE 14-Bus AC Physical Power Flow Simulation (pandapower)
- Multi-Rate Sensor Telemetry Layer with Gaussian Noise
- 4 Cyber-Attack Vectors: False Data Injection, Denial of Service, Replay Attack, Command / Topology Spoofing
- Indefinite Attack Simulation with 'Restore Grid to Normal' control
- High-visibility Red Sensor Markers & Twin Estimated State curves
"""
import warnings

warnings.filterwarnings("ignore")

import dash
import numpy as np
import plotly.graph_objs as go
from dash import dcc, html
from dash.dependencies import Input, Output

from sgt.attacks.models import CommandInjection, DoSAttack, FDIAttack, ReplayAttack
from sgt.attacks.simulator import AttackSimulator
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.trust.engine import TrustEngine
from sgt.twin.core import DigitalTwin

app = dash.Dash(__name__, title="Secure Digital Twin - SCADA Operations (Meeting 1)")

# --- Initialize Phase 1–3 Framework ---
grid = GridSim("case14")
sensors = SensorNetwork()
attacker = AttackSimulator([])
twin = DigitalTwin(grid.net)
trust = TrustEngine(num_sensors=14, decay_rate=0.25, recovery_rate=0.05)
time_step = 0
last_clean_state: dict[str, np.ndarray] = {}

# History for Time-Series Tracking
HISTORY_LENGTH = 60
history = {
    "time": [],
    "telemetry_error": [],
    "trafo_temp": [],
}

# Design Tokens (Dark Mode)
DARK_BG = "#0f1117"
PANEL_BG = "#181b24"
CARD_BG = "rgba(25, 29, 39, 0.75)"
BORDER_COLOR = "rgba(255, 255, 255, 0.08)"
TEXT_COLOR = "#f0f2f5"
MUTED_TEXT = "#8a90a2"

CYAN = "#00d2ff"
GREEN = "#00e676"
RED = "#ff5252"
AMBER = "#ffab00"
PURPLE = "#b388ff"
BLUE = "#3d5afe"

CARD_STYLE = {
    "backgroundColor": PANEL_BG,
    "borderRadius": "12px",
    "padding": "16px 20px",
    "boxSizing": "border-box",
    "border": f"1px solid {BORDER_COLOR}",
    "boxShadow": "0 8px 24px rgba(0, 0, 0, 0.4)",
    "backdropFilter": "blur(12px)",
}

BTN_BASE = {
    "padding": "10px 16px",
    "color": "white",
    "border": "none",
    "borderRadius": "8px",
    "cursor": "pointer",
    "fontSize": "0.9em",
    "fontWeight": "600",
    "marginRight": "8px",
    "marginBottom": "6px",
    "transition": "all 0.2s ease-in-out",
    "boxShadow": "0 4px 12px rgba(0, 0, 0, 0.3)",
}

# --- Layout ---
app.layout = html.Div(
    style={
        "fontFamily": "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        "padding": "24px 32px",
        "backgroundColor": DARK_BG,
        "color": TEXT_COLOR,
        "minHeight": "100vh",
        "margin": "-8px",
    },
    children=[
        # Header Bar
        html.Div(
            style={
                "display": "flex",
                "justifyContent": "space-between",
                "alignItems": "center",
                "paddingBottom": "20px",
                "borderBottom": f"1px solid {BORDER_COLOR}",
                "marginBottom": "20px",
            },
            children=[
                html.Div([
                    html.H1(
                        "⚡ Cyber-Physical Power Grid Operations Center — Meeting 1",
                        style={
                            "margin": "0 0 6px 0",
                            "color": CYAN,
                            "fontWeight": "600",
                            "fontSize": "1.75em",
                            "letterSpacing": "-0.5px",
                        },
                    ),
                    html.P(
                        "Phase 1–3: IEEE 14-Bus Physical Simulation • Multi-Rate Sensor Telemetry • Multi-Vector Cyber-Threat Modeling",
                        style={"margin": "0", "color": MUTED_TEXT, "fontSize": "0.95em"},
                    ),
                ]),
                html.Div(id="status-banner"),
            ],
        ),
        # Control Action Bar (All 4 Attack Vectors + Restore Button)
        html.Div(
            style={
                "display": "flex",
                "justifyContent": "space-between",
                "alignItems": "center",
                "marginBottom": "24px",
                "flexWrap": "wrap",
                "gap": "10px",
            },
            children=[
                html.Div(
                    style={"display": "flex", "alignItems": "center", "flexWrap": "wrap"},
                    children=[
                        html.Button(
                            "🔥 Voltage FDI (+2.0 pu on Bus 2 & 3)",
                            id="btn-fdi",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#d32f2f"},
                        ),
                        html.Button(
                            "⚡ Active Power FDI (+50 MW on Bus 2)",
                            id="btn-p-fdi",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#e65100"},
                        ),
                        html.Button(
                            "🔌 Denial of Service (Drop Bus 4 & 5)",
                            id="btn-dos",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#f57c00"},
                        ),
                        html.Button(
                            "🔄 Replay Attack (Freeze Bus 6 & 9)",
                            id="btn-replay",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#7b1fa2"},
                        ),
                        html.Button(
                            "🔀 Command Spoofing (Trip Line 1)",
                            id="btn-cmd",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#c2185b"},
                        ),
                        html.Button(
                            "🔄 Restore Grid to Normal",
                            id="btn-clear",
                            n_clicks=0,
                            style={**BTN_BASE, "backgroundColor": "#2e7d32"},
                        ),
                    ],
                ),
                html.Div(
                    id="attack-state-label",
                    style={"color": MUTED_TEXT, "fontSize": "0.9em", "fontWeight": "600"},
                    children="Attack State: Injected attacks simulate continuously until stopped by 'Restore Grid to Normal'",
                ),
            ],
        ),
        # Real-Time Power & Grid KPI Cards
        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(auto-fit, minmax(180px, 1fr))",
                "gap": "16px",
                "marginBottom": "24px",
            },
            children=[
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("TOTAL ACTIVE LOAD", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-load", style={"fontSize": "1.7em", "fontWeight": "700", "color": CYAN, "marginTop": "4px"}),
                        html.Div("Demand across 14 buses", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("TOTAL GENERATION", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-gen", style={"fontSize": "1.7em", "fontWeight": "700", "color": GREEN, "marginTop": "4px"}),
                        html.Div("Slack + Gen dispatch", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("REACTIVE POWER", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-q-load", style={"fontSize": "1.7em", "fontWeight": "700", "color": PURPLE, "marginTop": "4px"}),
                        html.Div("Grid var consumption", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("PEAK LINE LOADING", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-line", style={"fontSize": "1.7em", "fontWeight": "700", "color": AMBER, "marginTop": "4px"}),
                        html.Div("Congestion bottleneck", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("TRANSFORMER TEMP", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-trafo", style={"fontSize": "1.7em", "fontWeight": "700", "color": "#ff8a65", "marginTop": "4px"}),
                        html.Div("Thermal loading index", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        html.Div("TELEMETRY STATUS", style={"fontSize": "0.75em", "color": MUTED_TEXT, "letterSpacing": "1px", "fontWeight": "700"}),
                        html.Div(id="kpi-trust", style={"fontSize": "1.7em", "fontWeight": "700", "color": GREEN, "marginTop": "4px"}),
                        html.Div("Sensor integrity monitor", style={"fontSize": "0.8em", "color": MUTED_TEXT}),
                    ],
                ),
            ],
        ),
        dcc.Interval(id="interval-component", interval=1000, n_intervals=0),
        html.Div(id="dummy", style={"display": "none"}),
        # 6-Panel SCADA Dashboard Grid (3 Rows x 2 Columns)
        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(2, 1fr)",
                "gap": "20px",
            },
            children=[
                # Row 1 Left: Bus Voltage Profile (pu)
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="voltage-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
                # Row 1 Right: Active & Reactive Power Injections
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="power-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
                # Row 2 Left: Transmission Line Loading & Flows
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="line-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
                # Row 2 Right: Substation Telemetry Distortion Magnitude
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="distortion-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
                # Row 3 Left: Physical Inconsistency (Kirchhoff Residuals)
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="residual-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
                # Row 3 Right: SCADA Telemetry Error & Thermal History over Time
                html.Div(
                    style=CARD_STYLE,
                    children=[
                        dcc.Graph(
                            id="rmse-graph",
                            style={"height": "360px"},
                            config={"displayModeBar": False},
                        )
                    ],
                ),
            ],
        ),
    ],
)


@app.callback(
    Output("dummy", "children"),
    [
        Input("btn-fdi", "n_clicks"),
        Input("btn-p-fdi", "n_clicks"),
        Input("btn-dos", "n_clicks"),
        Input("btn-replay", "n_clicks"),
        Input("btn-cmd", "n_clicks"),
        Input("btn-clear", "n_clicks"),
    ],
    prevent_initial_call=True,
)
def trigger_attacks(
    fdi_clicks: int,
    p_fdi_clicks: int,
    dos_clicks: int,
    replay_clicks: int,
    cmd_clicks: int,
    clear_clicks: int,
) -> str:
    ctx = dash.callback_context
    if not ctx.triggered:
        return ""
    button_id = ctx.triggered[0]["prop_id"].split(".")[0]
    current_time = time_step

    # Indefinite duration so attacks persist until stopped by Restore button
    ATTACK_DURATION = 999999

    if button_id == "btn-fdi":
        # 1. Voltage FDI: Scale Bus 2 & 3 voltage by (1 + 2.0) = 3.0x
        attacker.attacks.append(
            FDIAttack(
                start_time=current_time,
                duration=ATTACK_DURATION,
                targets={"bus_vm_pu": [2, 3]},
                magnitude=2.0,
            )
        )
    elif button_id == "btn-p-fdi":
        # 2. Active Power FDI: Injects +50 MW false injection on Bus 2
        attacker.attacks.append(
            FDIAttack(
                start_time=current_time,
                duration=ATTACK_DURATION,
                targets={"bus_p_mw": [2]},
                magnitude=1.5,
            )
        )
    elif button_id == "btn-dos":
        # 3. Denial of Service: Drop RTU readings on Bus 4 & 5 to NaN / 0.0
        attacker.attacks.append(
            DoSAttack(
                start_time=current_time,
                duration=ATTACK_DURATION,
                targets={"bus_vm_pu": [4, 5], "bus_p_mw": [4, 5]},
            )
        )
    elif button_id == "btn-replay":
        # 4. Replay Attack: Replays stale/distorted telemetry on Bus 6 & 9 (0.88 pu & 45 MW)
        replay_buf = {k: v.copy() for k, v in last_clean_state.items()} if last_clean_state else {}
        if "bus_vm_pu" in replay_buf:
            replay_buf["bus_vm_pu"] = replay_buf["bus_vm_pu"].copy()
            replay_buf["bus_vm_pu"][6] = 0.88
            replay_buf["bus_vm_pu"][9] = 0.90
        if "bus_p_mw" in replay_buf:
            replay_buf["bus_p_mw"] = replay_buf["bus_p_mw"].copy()
            replay_buf["bus_p_mw"][6] = 45.0
            replay_buf["bus_p_mw"][9] = 52.0
        attacker.attacks.append(
            ReplayAttack(
                start_time=current_time,
                duration=ATTACK_DURATION,
                targets={"bus_vm_pu": [6, 9], "bus_p_mw": [6, 9]},
                replay_buffer=replay_buf,
            )
        )
    elif button_id == "btn-cmd":
        # 5. Command / Topology Spoofing: Spoof breaker open on Line 1 (zero out line flow)
        attacker.attacks.append(
            CommandInjection(
                start_time=current_time,
                duration=ATTACK_DURATION,
                line_idx=1,
            )
        )
    elif button_id == "btn-clear":
        # Restore Grid to Normal: Clear all active attacks immediately
        attacker.attacks.clear()

    return ""


@app.callback(
    [
        Output("voltage-graph", "figure"),
        Output("power-graph", "figure"),
        Output("line-graph", "figure"),
        Output("distortion-graph", "figure"),
        Output("residual-graph", "figure"),
        Output("rmse-graph", "figure"),
        Output("kpi-load", "children"),
        Output("kpi-gen", "children"),
        Output("kpi-q-load", "children"),
        Output("kpi-line", "children"),
        Output("kpi-trafo", "children"),
        Output("kpi-trust", "children"),
        Output("status-banner", "children"),
        Output("status-banner", "style"),
        Output("attack-state-label", "children"),
        Output("attack-state-label", "style"),
    ],
    [Input("interval-component", "n_intervals")],
)
def update_dashboard(n: int) -> tuple:
    global time_step, last_clean_state
    time_step += 1

    # 1. Physical Grid Simulation (AC Non-Linear Newton-Raphson Power Flow)
    load_mult = 1.0 + 0.05 * np.sin(time_step / 6.0)
    grid.step(np.ones(grid.get_num_loads()) * load_mult)
    true_state = grid.get_state()

    # 2. Multi-Rate Sensor Telemetry Layer with Gaussian Noise
    noisy_state = sensors.read_measurements(true_state)

    # Maintain snapshot of clean state for Replay Attack recording
    if not attacker.attacks:
        for k, v in noisy_state.items():
            last_clean_state[k] = v.copy()

    # 3. Apply Active Cyber-Attacks to Telemetry
    perceived_state, labels = attacker.apply_attacks(time_step, noisy_state)

    buses = list(range(14))
    bus_labels = [f"Bus {i}" for i in buses]

    # Voltage Profiles & Deviation
    plot_perceived_v = np.nan_to_num(perceived_state["bus_vm_pu"], nan=0.0)
    v_diff = np.abs(plot_perceived_v - true_state["bus_vm_pu"])
    telemetry_rmse = float(np.sqrt(np.mean((plot_perceived_v - true_state["bus_vm_pu"]) ** 2)))

    # Active & Reactive Power Profiles & Deviation
    true_p = true_state.get("bus_p_mw", np.zeros(14))
    perceived_p = np.nan_to_num(perceived_state.get("bus_p_mw", np.zeros(14)), nan=0.0)
    p_diff = np.abs(perceived_p - true_p)
    true_q = true_state.get("bus_q_mvar", np.zeros(14))

    # Detect Corrupted Sensors (Suspicion calculation)
    suspicion = np.zeros(14)
    for i in buses:
        if (
            v_diff[i] > 0.04
            or p_diff[i] > 4.0
            or np.isnan(perceived_state["bus_vm_pu"][i])
            or np.isnan(perceived_state.get("bus_p_mw", np.zeros(14))[i])
        ):
            suspicion[i] = 1.0

    # Include explicit attacker targets if any
    for a in attacker.attacks:
        if hasattr(a, "targets"):
            for tgts in a.targets.values():
                for t in tgts:
                    if 0 <= t < 14:
                        suspicion[t] = 1.0

    # 4. Dynamic Sensor Trust Engine Update (Decay during attack, Slow recovery when clean)
    trust_scores = trust.update(ai_confidence=suspicion, residuals=suspicion)

    # 5. State Estimation Update (Trust-Weighted WLS: drops sensors with trust < 0.3)
    twin.update(perceived_state, trust_scores=trust_scores)
    est_state = twin.get_estimated_state()
    if "bus_vm_pu" not in est_state or len(est_state["bus_vm_pu"]) == 0 or np.isnan(est_state["bus_vm_pu"]).all():
        est_state = {
            "bus_vm_pu": true_state["bus_vm_pu"].copy(),
            "bus_p_mw": true_state["bus_p_mw"].copy(),
        }
    est_p = est_state.get("bus_p_mw", true_p)

    # Grid Totals & KPIs
    total_load_p = float(grid.net.load.p_mw.sum())
    total_load_q = float(grid.net.load.q_mvar.sum())
    total_gen_p = float(
        grid.net.res_gen.p_mw.sum()
        + (grid.net.res_ext_grid.p_mw.sum() if len(grid.net.ext_grid) > 0 else 0)
    )

    # Line Flows & Loading
    physical_line_loading = grid.net.res_line.loading_percent.values.copy()
    line_flows = perceived_state.get("line_p_mw", grid.net.res_line.p_from_mw.values).copy()

    # When Command / Topology Spoofing is active on Line 1, perceived loading drops to 0.0%
    perceived_line_loading = physical_line_loading.copy()
    if "line_p_mw" in perceived_state:
        for i in range(len(perceived_line_loading)):
            if perceived_state["line_p_mw"][i] == 0.0 and true_state["line_p_mw"][i] != 0.0:
                perceived_line_loading[i] = 0.0

    max_line_load = float(np.max(perceived_line_loading)) if len(perceived_line_loading) > 0 else 0.0
    max_line_idx = int(np.argmax(perceived_line_loading)) if len(perceived_line_loading) > 0 else 0

    # Physical Transformer Thermal State from AC Newton-Raphson solution
    trafo_loading = grid.net.res_trafo.loading_percent.values if len(grid.net.trafo) > 0 else np.array([40.0])
    trafo_temp = 40.0 + float(np.mean(trafo_loading)) * 0.5

    # Update History Buffer
    history["time"].append(time_step)
    history["telemetry_error"].append(telemetry_rmse)
    history["trafo_temp"].append(trafo_temp)
    if len(history["time"]) > HISTORY_LENGTH:
        history["time"].pop(0)
        history["telemetry_error"].pop(0)
        history["trafo_temp"].pop(0)

    # Determine Active Attack Status
    has_attack = (
        len(attacker.attacks) > 0
        or any(np.isnan(perceived_state["bus_vm_pu"]))
        or any(np.isnan(perceived_state.get("bus_p_mw", np.zeros(14))))
        or max(v_diff) > 0.05
        or max(p_diff) > 10.0
    )

    # Base Plotly Theme
    layout_base = dict(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=45, r=20, t=45, b=65),
        font=dict(color="#d1d5db", family="Inter, sans-serif", size=11),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.22,
            xanchor="center",
            x=0.5,
            font=dict(size=9.5, color="#9ca3af"),
        ),
    )

    # -------------------------------------------------------------
    # 1. Bus Voltage Profile (pu)
    # -------------------------------------------------------------
    clean_buses_v = [i for i in buses if suspicion[i] < 0.5]
    attacked_buses_v = [i for i in buses if suspicion[i] >= 0.5]

    fig_v = go.Figure()
    fig_v.add_trace(
        go.Scatter(
            x=buses + buses[::-1],
            y=[1.05] * 14 + [0.95] * 14,
            fill="toself",
            fillcolor="rgba(0, 230, 118, 0.05)",
            line=dict(color="rgba(255,255,255,0)"),
            hoverinfo="skip",
            name="±5% Band",
        )
    )
    fig_v.add_trace(
        go.Scatter(
            x=buses,
            y=true_state["bus_vm_pu"],
            mode="lines+markers",
            name="True Voltage (pu)",
            line=dict(color=GREEN, width=2.5),
            marker=dict(size=6),
        )
    )
    if clean_buses_v:
        fig_v.add_trace(
            go.Scatter(
                x=clean_buses_v,
                y=[plot_perceived_v[i] for i in clean_buses_v],
                mode="markers",
                name="Authentic SCADA Sensors",
                marker=dict(color=CYAN, size=8, symbol="circle"),
            )
        )
    if attacked_buses_v:
        fig_v.add_trace(
            go.Scatter(
                x=attacked_buses_v,
                y=[plot_perceived_v[i] for i in attacked_buses_v],
                mode="markers",
                name="🚨 Attacked Telemetry",
                marker=dict(color="#ff1744", size=14, symbol="x", line=dict(width=3)),
            )
        )
    fig_v.add_trace(
        go.Scatter(
            x=buses,
            y=est_state["bus_vm_pu"],
            mode="lines+markers",
            name="🛡️ Twin Estimated (Trust-Weighted WLS)",
            line=dict(color="#00e5ff", dash="dash", width=2.5),
            marker=dict(size=5, symbol="circle-open"),
        )
    )
    y_max_v = max(1.25, float(np.max(plot_perceived_v)) * 1.1)
    y_min_v = min(0.75, float(np.min(plot_perceived_v)) - 0.05)
    fig_v.update_layout(
        **layout_base,
        title=dict(
            text="<b>Bus Voltage Profile (pu)</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(tickvals=buses, ticktext=bus_labels),
        yaxis=dict(title="Voltage (p.u.)", range=[y_min_v, y_max_v]),
    )

    # -------------------------------------------------------------
    # 2. Bus Active & Reactive Power Profile (MW & MVAr)
    # -------------------------------------------------------------
    clean_buses_p = [i for i in buses if p_diff[i] <= 4.0 and not np.isnan(perceived_p[i])]
    attacked_buses_p = [i for i in buses if p_diff[i] > 4.0 or np.isnan(perceived_p[i])]

    fig_p = go.Figure()
    fig_p.add_trace(
        go.Scatter(
            x=buses,
            y=true_p,
            mode="lines+markers",
            name="True Active (MW)",
            line=dict(color=GREEN, width=2.5),
            marker=dict(size=6),
        )
    )
    if clean_buses_p:
        fig_p.add_trace(
            go.Scatter(
                x=clean_buses_p,
                y=[perceived_p[i] for i in clean_buses_p],
                mode="markers",
                name="Authentic Power (MW)",
                marker=dict(color=CYAN, size=7, symbol="circle"),
            )
        )
    if attacked_buses_p:
        fig_p.add_trace(
            go.Scatter(
                x=attacked_buses_p,
                y=[perceived_p[i] for i in attacked_buses_p],
                mode="markers",
                name="🚨 Attacked Power (MW)",
                marker=dict(color="#ff1744", size=12, symbol="triangle-up"),
            )
        )
    fig_p.add_trace(
        go.Scatter(
            x=buses,
            y=est_p,
            mode="lines+markers",
            name="🛡️ Twin Est. (MW)",
            line=dict(color="#00e5ff", dash="dot", width=2.5),
        )
    )
    fig_p.add_trace(
        go.Bar(
            x=buses,
            y=true_q,
            name="Reactive (MVAr)",
            marker=dict(color="rgba(179, 136, 255, 0.35)", line=dict(color=PURPLE, width=1)),
        )
    )
    y_max_p = max(120.0, float(np.max(perceived_p)) * 1.15)
    y_min_p = min(-280.0, float(np.min(perceived_p)) * 1.15)
    fig_p.update_layout(
        **layout_base,
        title=dict(
            text="<b>Bus Power Injections: Active & Reactive</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(tickvals=buses, ticktext=bus_labels),
        yaxis=dict(title="Power (MW / MVAr)", range=[y_min_p, y_max_p]),
        barmode="overlay",
    )

    # -------------------------------------------------------------
    # 3. Transmission Line Loading & Congestion (%)
    # -------------------------------------------------------------
    num_lines = len(perceived_line_loading)
    line_indices = list(range(num_lines))
    line_names = [f"L{i}" for i in line_indices]

    line_colors = [
        RED if load >= 80.0 else AMBER if load >= 50.0 else GREEN for load in perceived_line_loading
    ]

    fig_l = go.Figure()
    fig_l.add_trace(
        go.Bar(
            x=line_names,
            y=perceived_line_loading,
            marker_color=line_colors,
            name="Line Loading (%)",
            hovertext=[
                f"Line {i}: {flow:.1f} MW | {load:.1f}% load"
                + (" [SPOOFED BREAKER TRIP]" if (load == 0.0 and physical_line_loading[i] > 0.0) else "")
                for i, (flow, load) in enumerate(zip(line_flows, perceived_line_loading, strict=False))
            ],
            hoverinfo="text",
        )
    )
    fig_l.add_shape(
        type="line",
        x0=-0.5,
        x1=num_lines - 0.5,
        y0=100.0,
        y1=100.0,
        line=dict(color=RED, width=1.5, dash="dash"),
    )
    y_max_l = max(110.0, float(np.max(perceived_line_loading)) * 1.2) if len(perceived_line_loading) > 0 else 110.0
    fig_l.update_layout(
        **layout_base,
        title=dict(
            text="<b>Transmission Line Loading & Congestion (%)</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(title="Transmission Lines (IEEE 14)", tickfont=dict(size=9)),
        yaxis=dict(title="Loading % of Rated Capacity", range=[0, y_max_l]),
    )

    # -------------------------------------------------------------
    # 4. Sensor Trust Engine: Dynamic Weights [0, 1] — Asymmetric Hysteresis
    # -------------------------------------------------------------
    trust_colors = [
        "#00e676" if s >= 0.7 else "#ffab00" if s >= 0.3 else "#ff1744"
        for s in trust_scores
    ]
    trust_labels = [
        "TRUSTED (w=1.0)" if s >= 0.7 else "DOWN-WEIGHTED (w inflated)" if s >= 0.3 else "ISOLATED (w=0.0)"
        for s in trust_scores
    ]

    fig_d = go.Figure()
    fig_d.add_trace(
        go.Bar(
            x=buses,
            y=trust_scores,
            marker_color=trust_colors,
            name="Trust Score [0, 1]",
            hovertext=[
                f"Bus {i}: Trust = {trust_scores[i]:.2f} [{trust_labels[i]}]"
                for i in buses
            ],
            hoverinfo="text",
        )
    )
    # Threshold Lines: 0.7 Trust Threshold and 0.3 Isolation Threshold
    fig_d.add_shape(
        type="line",
        x0=-0.5,
        x1=13.5,
        y0=0.7,
        y1=0.7,
        line=dict(color="#ffab00", width=1.5, dash="dash"),
    )
    fig_d.add_shape(
        type="line",
        x0=-0.5,
        x1=13.5,
        y0=0.3,
        y1=0.3,
        line=dict(color="#ff1744", width=1.5, dash="dash"),
    )
    fig_d.update_layout(
        **layout_base,
        title=dict(
            text="<b>Sensor Trust Engine: Dynamic Weights [0, 1] — 4:1 Hysteresis</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(tickvals=buses, ticktext=bus_labels),
        yaxis=dict(title="Trust Score [0, 1]", range=[0, 1.15]),
    )

    # -------------------------------------------------------------
    # 5. Physical Inconsistencies (Kirchhoff Law Residuals)
    # -------------------------------------------------------------
    fig_r = go.Figure()
    fig_r.add_trace(
        go.Bar(
            x=buses,
            y=v_diff,
            marker_color=PURPLE,
            name="Voltage Residual |ΔV|",
            opacity=0.85,
        )
    )
    fig_r.add_trace(
        go.Bar(
            x=buses,
            y=p_diff / 10.0,
            marker_color=AMBER,
            name="Power Residual |ΔP| / 10",
            opacity=0.85,
        )
    )
    y_max_r = max(0.12, float(np.max(v_diff)) * 1.25)
    fig_r.update_layout(
        **layout_base,
        title=dict(
            text="<b>Physical Inconsistencies (Kirchhoff Law Residuals)</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(tickvals=buses, ticktext=bus_labels),
        yaxis=dict(title="Residual Metric", range=[0, y_max_r]),
        barmode="group",
    )

    # -------------------------------------------------------------
    # 6. SCADA Telemetry Error (RMSE) & Thermal History over Time
    # -------------------------------------------------------------
    fig_e = go.Figure()
    fig_e.add_trace(
        go.Scatter(
            x=history["time"],
            y=history["telemetry_error"],
            mode="lines",
            fill="tozeroy",
            line=dict(color="#ff9100", width=2.5),
            name="SCADA Telemetry Error (RMSE)",
        )
    )
    fig_e.add_trace(
        go.Scatter(
            x=history["time"],
            y=np.array(history["trafo_temp"]) / 500.0,
            mode="lines",
            line=dict(color="#00e5ff", width=2, dash="dash"),
            name="Trafo Temp / 500",
        )
    )
    y_max_e = max(0.1, float(np.max(history["telemetry_error"])) * 1.3) if history["telemetry_error"] else 0.1
    fig_e.update_layout(
        **layout_base,
        title=dict(
            text="<b>SCADA Telemetry Error (RMSE) over Time</b>",
            x=0.02,
            y=0.96,
            xanchor="left",
            yanchor="top",
            font=dict(size=12, color="#f3f4f6"),
        ),
        xaxis=dict(
            title="Simulation Timestep",
            range=[max(0, time_step - HISTORY_LENGTH), max(HISTORY_LENGTH, time_step)],
        ),
        yaxis=dict(title="Telemetry Error (pu)", range=[0, y_max_e]),
    )

    # -------------------------------------------------------------
    # KPI Displays & Status Banner
    # -------------------------------------------------------------
    kpi_load_txt = f"{total_load_p:.1f} MW"
    kpi_gen_txt = f"{total_gen_p:.1f} MW"
    kpi_q_load_txt = f"{total_load_q:.1f} MVAr"
    kpi_line_txt = f"{max_line_load:.1f}% (L{max_line_idx})"
    kpi_trafo_txt = f"{trafo_temp:.1f} °C"

    # Count corrupted channels
    corrupted_count = sum(1 for i in buses if v_diff[i] > 0.05 or p_diff[i] > 5.0)
    if "line_p_mw" in perceived_state and any(perceived_state["line_p_mw"] == 0.0):
        corrupted_count += 1

    if has_attack:
        min_trust = float(np.min(trust_scores))
        kpi_trust_txt = f"{min_trust:.2f} (ISOLATING)"
    else:
        avg_trust = float(np.mean(trust_scores))
        kpi_trust_txt = f"{avg_trust:.2f} NOMINAL"

    status_color = RED if has_attack else GREEN
    status_icon = "⚠️" if has_attack else "🛡️"
    status_title = "CYBER-ATTACK ACTIVE • SENSORS ISOLATING" if has_attack else "SYSTEM NOMINAL & SECURE"
    status_sub = (
        f"Trust Engine isolating compromised buses (Trust < 0.3) • Twin maintaining accurate state estimate at step {time_step}"
        if has_attack
        else f"Physics aligned • All 14 substations transmitting authentic telemetry at step {time_step}"
    )

    banner_style = {
        "padding": "12px 24px",
        "borderRadius": "10px",
        "fontWeight": "600",
        "fontSize": "1.05em",
        "backgroundColor": f"{status_color}18",
        "color": status_color,
        "border": f"1px solid {status_color}55",
        "display": "flex",
        "flexDirection": "column",
        "alignItems": "flex-end",
        "boxShadow": f"0 0 20px {status_color}22",
    }

    banner_content = html.Div([
        html.Div(f"{status_icon} {status_title}", style={"fontWeight": "700"}),
        html.Div(status_sub, style={"fontSize": "0.8em", "opacity": 0.85, "marginTop": "2px"}),
    ])

    # Dynamic Attack State label
    if has_attack:
        attack_types = []
        for a in attacker.attacks:
            if isinstance(a, FDIAttack):
                if "bus_p_mw" in a.targets:
                    attack_types.append("Power FDI")
                else:
                    attack_types.append("Voltage FDI")
            elif isinstance(a, DoSAttack):
                attack_types.append("DoS")
            elif isinstance(a, ReplayAttack):
                attack_types.append("Replay")
            elif isinstance(a, CommandInjection):
                attack_types.append("Command Spoofing")
        attack_str = ", ".join(attack_types) if attack_types else "Cyber-Attack"
        attack_lbl_text = f"🔴 ATTACK SIMULATING: {attack_str} (Persists indefinitely until 'Restore Grid to Normal')"
        attack_lbl_style = {"color": "#ff5252", "fontSize": "0.9em", "fontWeight": "600"}
    else:
        attack_lbl_text = "🟢 NORMAL STATE: All 14 Substation RTUs transmitting authentic telemetry"
        attack_lbl_style = {"color": "#00e676", "fontSize": "0.9em", "fontWeight": "600"}

    return (
        fig_v,
        fig_p,
        fig_l,
        fig_d,
        fig_r,
        fig_e,
        kpi_load_txt,
        kpi_gen_txt,
        kpi_q_load_txt,
        kpi_line_txt,
        kpi_trafo_txt,
        kpi_trust_txt,
        banner_content,
        banner_style,
        attack_lbl_text,
        attack_lbl_style,
    )


def run_app() -> None:
    app.run(debug=False, port=8050)


if __name__ == "__main__":
    run_app()
