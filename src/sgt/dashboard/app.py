"""
Final Demonstration Dashboard for the Trust-Aware Secure Digital Twin Framework.
Minimal light-theme operations dashboard with autonomous attack detection,
trust-weighted WLS recovery, and smooth restoration back to a healthy state.
"""
import os
import threading
import time
from pathlib import Path
from typing import Any

import dash
import numpy as np
from dash import dcc, html
from dash.dependencies import Input, Output

from sgt.dashboard.controller import (
    DashboardController,
    DashboardSnapshot,
    LifecycleStage,
)
from sgt.dashboard.figures import (
    AMBER,
    GREEN,
    RED,
    build_error_history_figure,
    build_line_flow_figure,
    build_power_figure,
    build_residual_figure,
    build_trust_figure,
    build_voltage_figure,
)

PAGE_BG = "#f8fafc"
SURFACE_BG = "#ffffff"
BORDER_COLOR = "#e2e8f0"
TEXT_PRIMARY = "#0f172a"
TEXT_MUTED = "#64748b"

CARD_STYLE: dict[str, Any] = {
    "backgroundColor": SURFACE_BG,
    "borderRadius": "10px",
    "padding": "16px 18px",
    "boxSizing": "border-box",
    "border": f"1px solid {BORDER_COLOR}",
    "boxShadow": "0 1px 2px rgba(15, 23, 42, 0.04)",
}

ATTACK_CONTROLS: list[tuple[str, str, str, str, str]] = [
    ("btn-fdi", "voltage_fdi", "Voltage FDI", "Bus 2, 3", "Injects +2.0 pu false voltage scaling on Bus 2 & 3"),
    ("btn-p-fdi", "power_fdi", "Power FDI", "Bus 2", "Injects +150% active power falsification on Bus 2"),
    ("btn-dos", "dos", "DoS Dropout", "Bus 4, 5", "Drops RTU telemetry packets to NaN on Bus 4 & 5"),
    ("btn-replay", "replay", "Replay Attack", "Bus 6, 9", "Replays stale frozen telemetry on Bus 6 & 9"),
    ("btn-cmd", "command", "Command Spoofing", "Line 1", "Spoofs unauthorized breaker trip on Transmission Line 1"),
]

LIFECYCLE_STEPS: list[tuple[str, str]] = [
    ("Normal Operation", "Baseline"),
    ("Attack Detected", "Auto-Flagged"),
    ("Recovery Started", "WLS Mitigation"),
    ("Recovery Completed", "Verified"),
    ("Healthy State Restored", "Nominal"),
]

STAGE_INDEX_MAP: dict[LifecycleStage, int] = {
    LifecycleStage.NORMAL: 0,
    LifecycleStage.ATTACK_DETECTED: 1,
    LifecycleStage.THREAT_ANALYSIS: 1,
    LifecycleStage.RECOVERY_STARTED: 2,
    LifecycleStage.RECOVERY_COMPLETED: 3,
    LifecycleStage.HEALTHY_RESTORED: 4,
}


def _kpi_card(title: str, value_id: str, subtitle: str, initial_value: str) -> html.Div:
    return html.Div(
        className="kpi-card",
        children=[
            html.Div(
                title,
                style={
                    "fontSize": "0.71em",
                    "color": TEXT_MUTED,
                    "letterSpacing": "0.06em",
                    "fontWeight": "600",
                },
            ),
            html.Div(
                initial_value,
                id=value_id,
                className="tabular-nums",
                style={
                    "fontSize": "1.52em",
                    "fontWeight": "600",
                    "color": TEXT_PRIMARY,
                    "marginTop": "5px",
                    "letterSpacing": "-0.02em",
                },
            ),
            html.Div(
                subtitle,
                style={"fontSize": "0.77em", "color": TEXT_MUTED, "marginTop": "3px"},
            ),
        ],
    )


def _integrity_kpi_card(
    initial_val: str,
    initial_style: dict[str, Any],
    initial_badge: str,
    initial_badge_style: dict[str, Any],
    initial_sub: str,
) -> html.Div:
    return html.Div(
        id="kpi-integrity-card",
        className="kpi-card",
        children=[
            html.Div(
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"},
                children=[
                    html.Span(
                        "SYSTEM INTEGRITY",
                        style={
                            "fontSize": "0.71em",
                            "color": TEXT_MUTED,
                            "letterSpacing": "0.06em",
                            "fontWeight": "600",
                        },
                    ),
                    html.Span(
                        initial_badge,
                        id="kpi-trust-badge",
                        style=initial_badge_style,
                    ),
                ],
            ),
            html.Div(
                initial_val,
                id="kpi-trust",
                className="tabular-nums",
                style=initial_style,
            ),
            html.Div(
                initial_sub,
                id="kpi-trust-sub",
                style={"fontSize": "0.77em", "color": TEXT_MUTED, "marginTop": "3px"},
            ),
        ],
    )


def _graph_card(graph_id: str, initial_figure: Any) -> html.Div:
    return html.Div(
        style=CARD_STYLE,
        children=[
            dcc.Graph(
                id=graph_id,
                figure=initial_figure,
                style={"height": "345px"},
                config={"displayModeBar": False},
            )
        ],
    )


def _render_status_indicator(snap: DashboardSnapshot) -> tuple[html.Div, dict[str, Any]]:
    stage = snap.stage
    if stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}:
        dot_class = "status-dot-red"
        text_color = "#b91c1c"
        bg_color = "#fef2f2"
        border_color = "#fecaca"
        title = "Under Attack · Threat Analysis" if stage == LifecycleStage.THREAT_ANALYSIS else "Under Attack · Detected"
        targets = ", ".join(snap.detected_attack_labels) if snap.detected_attack_labels else "Telemetry Anomaly"
        subtitle = f"{targets} · Auto-isolating compromised sensors"
    elif stage == LifecycleStage.RECOVERY_STARTED:
        dot_class = "status-dot-amber"
        text_color = "#b45309"
        bg_color = "#fffbeb"
        border_color = "#fde68a"
        title = f"Recovery in Progress · {snap.recovery_progress}%"
        subtitle = "Sanitizing telemetry & rebuilding sensor trust"
    elif stage == LifecycleStage.RECOVERY_COMPLETED:
        dot_class = "status-dot-green"
        text_color = "#15803d"
        bg_color = "#f0fdf4"
        border_color = "#bbf7d0"
        title = "Healthy · Recovery Completed"
        subtitle = "All 14 substation RTUs verified"
    elif stage == LifecycleStage.HEALTHY_RESTORED:
        dot_class = "status-dot-green"
        text_color = "#15803d"
        bg_color = "#f0fdf4"
        border_color = "#bbf7d0"
        title = "Healthy · State Restored"
        subtitle = "All 14 substations nominal & aligned"
    else:
        dot_class = "status-dot-green"
        text_color = "#15803d"
        bg_color = "#f0fdf4"
        border_color = "#bbf7d0"
        title = "Healthy · Normal Operation"
        subtitle = "All 14 substations nominal & aligned"

    style: dict[str, Any] = {
        "padding": "10px 16px",
        "borderRadius": "10px",
        "backgroundColor": bg_color,
        "color": text_color,
        "border": f"1px solid {border_color}",
        "display": "flex",
        "alignItems": "center",
        "minWidth": "310px",
        "justifyContent": "space-between",
        "gap": "14px",
    }
    content = html.Div(
        style={"display": "flex", "alignItems": "center", "justifyContent": "space-between", "width": "100%", "gap": "14px"},
        children=[
            html.Div(
                style={"display": "flex", "alignItems": "center", "gap": "10px"},
                children=[
                    html.Span(className=dot_class),
                    html.Div(
                        [
                            html.Div(title, style={"fontWeight": "600", "fontSize": "0.9em"}),
                            html.Div(subtitle, style={"fontSize": "0.76em", "color": TEXT_MUTED, "marginTop": "1px"}),
                        ]
                    ),
                ],
            ),
            html.Span(
                f"Step {snap.time_step}",
                className="tabular-nums",
                style={
                    "fontSize": "0.74em",
                    "fontWeight": "600",
                    "color": TEXT_MUTED,
                    "backgroundColor": "rgba(255,255,255,0.75)",
                    "border": f"1px solid {border_color}",
                    "padding": "3px 8px",
                    "borderRadius": "6px",
                    "whiteSpace": "nowrap",
                },
            ),
        ],
    )
    return content, style


def _render_lifecycle_panel(snap: DashboardSnapshot) -> html.Div:
    active_idx = STAGE_INDEX_MAP[snap.stage]
    timeline_items: list[Any] = []

    for idx, (label, sublabel) in enumerate(LIFECYCLE_STEPS):
        display_label = "Threat Analysis" if idx == 1 and snap.stage == LifecycleStage.THREAT_ANALYSIS else label
        is_completed = idx < active_idx
        is_active = idx == active_idx

        if is_completed:
            circle_style = {
                "backgroundColor": "#16a34a",
                "color": "#ffffff",
                "border": "1.5px solid #16a34a",
            }
            circle_text = "✓"
            title_color = "#15803d"
            sub_color = TEXT_MUTED
        elif is_active:
            if snap.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}:
                accent = RED
                ring_shadow = "0 0 0 4px rgba(220, 38, 38, 0.14)"
                title_color = "#b91c1c"
            elif snap.stage == LifecycleStage.RECOVERY_STARTED:
                accent = AMBER
                ring_shadow = "0 0 0 4px rgba(217, 119, 6, 0.15)"
                title_color = "#b45309"
            else:
                accent = GREEN
                ring_shadow = "0 0 0 4px rgba(22, 163, 74, 0.14)"
                title_color = "#15803d"
            circle_style = {
                "backgroundColor": accent,
                "color": "#ffffff",
                "border": f"1.5px solid {accent}",
                "boxShadow": ring_shadow,
            }
            circle_text = "✓" if snap.stage in {LifecycleStage.RECOVERY_COMPLETED, LifecycleStage.HEALTHY_RESTORED} else str(idx + 1)
            sub_color = title_color
        else:
            circle_style = {
                "backgroundColor": "#f8fafc",
                "color": TEXT_MUTED,
                "border": "1.5px solid #cbd5e1",
            }
            circle_text = str(idx + 1)
            title_color = TEXT_MUTED
            sub_color = "#94a3b8"

        timeline_items.append(
            html.Div(
                style={"display": "flex", "alignItems": "center", "gap": "9px", "whiteSpace": "nowrap"},
                children=[
                    html.Span(circle_text, className="step-circle", style=circle_style),
                    html.Div(
                        [
                            html.Div(
                                display_label,
                                style={"fontSize": "0.82em", "fontWeight": "600" if is_active else "500", "color": title_color},
                            ),
                            html.Div(
                                sublabel,
                                style={"fontSize": "0.7em", "color": sub_color},
                            ),
                        ]
                    ),
                ],
            )
        )

        if idx < len(LIFECYCLE_STEPS) - 1:
            if idx < active_idx:
                conn_color = AMBER if snap.stage == LifecycleStage.RECOVERY_STARTED and idx == 1 else "#86efac"
            else:
                conn_color = "#e2e8f0"
            timeline_items.append(html.Div(className="step-connector", style={"backgroundColor": conn_color}))

    if snap.stage == LifecycleStage.RECOVERY_STARTED:
        bar_width = f"{snap.recovery_progress}%"
        bar_color = AMBER
        bar_cls = "recovery-progress-fill recovery-progress-shimmer"
        badge_text = f"Recovering · {snap.recovery_progress}%"
        badge_bg = "#fffbeb"
        badge_border = "#fde68a"
        badge_color = "#b45309"
    elif snap.stage in {LifecycleStage.RECOVERY_COMPLETED, LifecycleStage.HEALTHY_RESTORED}:
        bar_width = "100%"
        bar_color = GREEN
        bar_cls = "recovery-progress-fill"
        badge_text = "Restored · 100%"
        badge_bg = "#f0fdf4"
        badge_border = "#bbf7d0"
        badge_color = "#15803d"
    elif snap.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}:
        bar_width = "100%"
        bar_color = RED
        bar_cls = "recovery-progress-fill recovery-progress-shimmer"
        badge_text = "Threat Active · Isolating"
        badge_bg = "#fef2f2"
        badge_border = "#fecaca"
        badge_color = "#b91c1c"
    else:
        bar_width = "0%"
        bar_color = "#94a3b8"
        bar_cls = "recovery-progress-fill"
        badge_text = "Idle · Nominal"
        badge_bg = "#f8fafc"
        badge_border = BORDER_COLOR
        badge_color = TEXT_MUTED

    return html.Div(
        style={**CARD_STYLE, "marginBottom": "14px", "padding": "14px 18px"},
        children=[
            html.Div(
                style={
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "space-between",
                    "marginBottom": "12px",
                    "gap": "12px",
                    "flexWrap": "wrap",
                },
                children=[
                    html.Div(
                        style={"display": "flex", "alignItems": "center", "gap": "10px"},
                        children=[
                            html.Span(
                                "DEFENSE LIFECYCLE",
                                style={
                                    "fontSize": "0.71em",
                                    "fontWeight": "700",
                                    "letterSpacing": "0.06em",
                                    "color": TEXT_MUTED,
                                },
                            ),
                            html.Span("·", style={"color": "#cbd5e1"}),
                            html.Span(
                                snap.recovery_phase_label,
                                style={"fontSize": "0.82em", "color": TEXT_PRIMARY, "fontWeight": "500"},
                            ),
                        ],
                    ),
                    html.Div(
                        style={"display": "flex", "alignItems": "center", "gap": "10px"},
                        children=[
                            html.Span(
                                f"Twin RMSE: {snap.twin_rmse:.4f} pu",
                                className="tabular-nums",
                                style={"fontSize": "0.76em", "color": TEXT_MUTED, "fontWeight": "500"},
                            ),
                            html.Span(
                                badge_text,
                                className="tabular-nums",
                                style={
                                    "fontSize": "0.75em",
                                    "fontWeight": "600",
                                    "color": badge_color,
                                    "backgroundColor": badge_bg,
                                    "border": f"1px solid {badge_border}",
                                    "padding": "3px 9px",
                                    "borderRadius": "999px",
                                },
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                style={"display": "flex", "alignItems": "center", "justifyContent": "space-between", "flexWrap": "wrap", "rowGap": "10px"},
                children=timeline_items,
            ),
            html.Div(
                className="recovery-progress-track",
                children=[
                    html.Div(
                        className=bar_cls,
                        style={"width": bar_width, "backgroundColor": bar_color},
                    )
                ],
            ),
        ],
    )


def _build_dashboard_payload(snap: DashboardSnapshot) -> tuple[Any, ...]:
    fig_v = build_voltage_figure(snap)
    fig_p = build_power_figure(snap)
    fig_l = build_line_flow_figure(snap)
    fig_t = build_trust_figure(snap)
    fig_r = build_residual_figure(snap)
    fig_e = build_error_history_figure(snap)

    min_trust = min(float(np.min(snap.bus_trust)), float(np.min(snap.line_trust)))
    avg_trust = float(np.mean(snap.bus_trust))
    trusted_buses = int(np.sum(snap.bus_trust >= 0.7))

    if snap.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}:
        trust_txt = f"{min_trust:.2f}"
        trust_color = RED
        badge_txt = "Isolating"
        badge_style = {
            "fontSize": "0.7em",
            "fontWeight": "600",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": "#fef2f2",
            "color": "#b91c1c",
            "border": "1px solid #fecaca",
        }
        trust_sub = f"{trusted_buses}/14 buses trusted · WLS active"
        state_lbl = "Attack active · Auto-recovery starts automatically"
    elif snap.stage == LifecycleStage.RECOVERY_STARTED:
        trust_txt = f"{min_trust:.2f}"
        trust_color = AMBER
        badge_txt = f"{snap.recovery_progress}%"
        badge_style = {
            "fontSize": "0.7em",
            "fontWeight": "600",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": "#fffbeb",
            "color": "#b45309",
            "border": "1px solid #fde68a",
        }
        trust_sub = f"{trusted_buses}/14 buses trusted · Restoring"
        state_lbl = f"Mitigating attack · {snap.recovery_progress}% complete"
    else:
        trust_txt = f"{avg_trust:.2f}"
        trust_color = GREEN
        badge_txt = "Nominal"
        badge_style = {
            "fontSize": "0.7em",
            "fontWeight": "600",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": "#f0fdf4",
            "color": "#15803d",
            "border": "1px solid #bbf7d0",
        }
        trust_sub = f"{trusted_buses}/14 buses trusted"
        state_lbl = "Click any attack scenario to test autonomous recovery"

    banner_content, banner_style = _render_status_indicator(snap)
    lifecycle_panel = _render_lifecycle_panel(snap)

    active_cls = (
        "attack-pill-recovering"
        if snap.stage == LifecycleStage.RECOVERY_STARTED
        else "attack-pill-active"
    )
    btn_classes = [
        active_cls if kind in snap.active_attack_kinds else "attack-pill"
        for _btn_id, kind, _label, _tag, _tip in ATTACK_CONTROLS
    ]

    return (
        fig_v,
        fig_p,
        fig_l,
        fig_t,
        fig_r,
        fig_e,
        f"{snap.total_load_p:.1f} MW",
        f"{snap.total_gen_p:.1f} MW",
        f"{snap.total_load_q:.1f} MVAr",
        f"{snap.peak_line_load:.1f}% (L{snap.peak_line_idx})",
        f"{snap.trafo_temp:.1f} °C",
        trust_txt,
        {
            "fontSize": "1.52em",
            "fontWeight": "600",
            "color": trust_color,
            "marginTop": "5px",
            "letterSpacing": "-0.02em",
        },
        badge_txt,
        badge_style,
        trust_sub,
        banner_content,
        banner_style,
        lifecycle_panel,
        state_lbl,
        *btn_classes,
    )


controller = DashboardController()
ASSETS_DIR = str(Path(__file__).resolve().parent / "assets")
app = dash.Dash(
    __name__,
    assets_folder=ASSETS_DIR,
    title="Secure Digital Twin — Power Grid Defense",
)
server = app.server


def healthz() -> tuple[str, int]:
    """Lightweight health check endpoint for cloud deployment probes."""
    return "ok", 200


server.add_url_rule("/healthz", view_func=healthz)

_initial_payload = _build_dashboard_payload(controller.step())

app.layout = html.Div(
    style={
        "fontFamily": "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        "padding": "20px 28px",
        "backgroundColor": PAGE_BG,
        "color": TEXT_PRIMARY,
        "minHeight": "100vh",
        "margin": "-8px",
    },
    children=[
        # Header & Top-Right Status Indicator
        html.Div(
            style={
                "display": "flex",
                "justifyContent": "space-between",
                "alignItems": "center",
                "paddingBottom": "16px",
                "borderBottom": f"1px solid {BORDER_COLOR}",
                "marginBottom": "14px",
                "gap": "16px",
                "flexWrap": "wrap",
            },
            children=[
                html.Div(
                    [
                        html.H1(
                            "Secure Digital Twin — Power Grid Telemetry & Defense",
                            style={
                                "margin": "0 0 3px 0",
                                "color": TEXT_PRIMARY,
                                "fontWeight": "600",
                                "fontSize": "1.35em",
                                "letterSpacing": "-0.02em",
                            },
                        ),
                        html.P(
                            "IEEE 14-Bus AC Simulation · Automatic Detection · Trust-Weighted WLS Recovery",
                            style={"margin": "0", "color": TEXT_MUTED, "fontSize": "0.85em"},
                        ),
                    ]
                ),
                html.Div(
                    _initial_payload[16],
                    id="status-banner",
                    className="status-banner-transition",
                    style=_initial_payload[17],
                ),
            ],
        ),
        # Interactive Attack Simulation Bar
        html.Div(
            style={
                **CARD_STYLE,
                "display": "flex",
                "justifyContent": "space-between",
                "alignItems": "center",
                "marginBottom": "14px",
                "padding": "11px 16px",
                "flexWrap": "wrap",
                "gap": "12px",
            },
            children=[
                html.Div(
                    style={"display": "flex", "alignItems": "center", "flexWrap": "wrap", "gap": "8px"},
                    children=[
                        html.Span(
                            "SIMULATE ATTACK",
                            style={
                                "fontSize": "0.71em",
                                "fontWeight": "700",
                                "letterSpacing": "0.06em",
                                "color": TEXT_MUTED,
                                "marginRight": "4px",
                            },
                        ),
                        *[
                            html.Button(
                                id=btn_id,
                                className=_initial_payload[20 + idx],
                                n_clicks=0,
                                title=tooltip,
                                children=[
                                    html.Span(label),
                                    html.Span(target_tag, className="attack-pill-tag"),
                                ],
                            )
                            for idx, (btn_id, _kind, label, target_tag, tooltip) in enumerate(ATTACK_CONTROLS)
                        ],
                    ],
                ),
                html.Div(
                    _initial_payload[19],
                    id="attack-state-label",
                    className="tabular-nums",
                    style={"fontSize": "0.8em", "fontWeight": "500", "color": TEXT_MUTED},
                ),
            ],
        ),
        # Unified Lifecycle Stepper & Progress Track
        html.Div(_initial_payload[18], id="lifecycle-panel"),
        # Real-Time KPI Cards
        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(auto-fit, minmax(175px, 1fr))",
                "gap": "12px",
                "marginBottom": "16px",
            },
            children=[
                _kpi_card("TOTAL ACTIVE LOAD", "kpi-load", "Demand across 14 buses", _initial_payload[6]),
                _kpi_card("TOTAL GENERATION", "kpi-gen", "Slack + Gen dispatch", _initial_payload[7]),
                _kpi_card("REACTIVE POWER", "kpi-q-load", "Grid var consumption", _initial_payload[8]),
                _kpi_card("PEAK LINE LOADING", "kpi-line", "Congestion bottleneck", _initial_payload[9]),
                _kpi_card("TRANSFORMER TEMP", "kpi-trafo", "Thermal loading index", _initial_payload[10]),
                _integrity_kpi_card(
                    _initial_payload[11],
                    _initial_payload[12],
                    _initial_payload[13],
                    _initial_payload[14],
                    _initial_payload[15],
                ),
            ],
        ),
        dcc.Interval(id="interval-component", interval=2000, n_intervals=0),
        # 6-Panel SCADA Dashboard Grid
        html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(2, 1fr)",
                "gap": "14px",
            },
            children=[
                _graph_card("voltage-graph", _initial_payload[0]),
                _graph_card("power-graph", _initial_payload[1]),
                _graph_card("line-graph", _initial_payload[2]),
                _graph_card("trust-graph", _initial_payload[3]),
                _graph_card("residual-graph", _initial_payload[4]),
                _graph_card("rmse-graph", _initial_payload[5]),
            ],
        ),
    ],
)


_ui_lock = threading.Lock()
_last_step_ts = 0.0
_ATTACK_MAP = {btn_id: kind for btn_id, kind, _label, _tag, _tip in ATTACK_CONTROLS}


@app.callback(
    [
        Output("voltage-graph", "figure"),
        Output("power-graph", "figure"),
        Output("line-graph", "figure"),
        Output("trust-graph", "figure"),
        Output("residual-graph", "figure"),
        Output("rmse-graph", "figure"),
        Output("kpi-load", "children"),
        Output("kpi-gen", "children"),
        Output("kpi-q-load", "children"),
        Output("kpi-line", "children"),
        Output("kpi-trafo", "children"),
        Output("kpi-trust", "children"),
        Output("kpi-trust", "style"),
        Output("kpi-trust-badge", "children"),
        Output("kpi-trust-badge", "style"),
        Output("kpi-trust-sub", "children"),
        Output("status-banner", "children"),
        Output("status-banner", "style"),
        Output("lifecycle-panel", "children"),
        Output("attack-state-label", "children"),
        *[Output(btn_id, "className") for btn_id, _kind, _label, _tag, _tip in ATTACK_CONTROLS],
    ],
    [
        Input("interval-component", "n_intervals"),
        *[Input(btn_id, "n_clicks") for btn_id, _kind, _label, _tag, _tip in ATTACK_CONTROLS],
    ],
    prevent_initial_call=True,
)
def update_dashboard(
    _n: int,
    *_clicks: int,
) -> tuple[Any, ...]:
    global _last_step_ts

    triggered_id = ""
    try:
        ctx_triggered = dash.callback_context.triggered
        if ctx_triggered:
            triggered_ids = [str(item["prop_id"].split(".")[0]) for item in ctx_triggered]
            attack_hits = [tid for tid in triggered_ids if tid in _ATTACK_MAP]
            triggered_id = attack_hits[0] if attack_hits else triggered_ids[0]
    except Exception:  # noqa: BLE001
        triggered_id = ""

    if triggered_id in _ATTACK_MAP:
        with _ui_lock:
            controller.trigger_attack(_ATTACK_MAP[triggered_id])
            payload = _build_dashboard_payload(controller.step())
            _last_step_ts = time.monotonic()
            return payload

    if triggered_id == "interval-component":
        if not _ui_lock.acquire(blocking=False):
            return (dash.no_update,) * 25
        try:
            if time.monotonic() - _last_step_ts < 0.7:
                return (dash.no_update,) * 25
            payload = _build_dashboard_payload(controller.step())
            _last_step_ts = time.monotonic()
            return payload
        finally:
            _ui_lock.release()

    with _ui_lock:
        payload = _build_dashboard_payload(controller.step())
        _last_step_ts = time.monotonic()
        return payload


def run_app() -> None:
    default_host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    host = os.environ.get("HOST", default_host)
    port = int(os.environ.get("PORT", "8050"))
    app.run(debug=False, host=host, port=port)


if __name__ == "__main__":
    run_app()
