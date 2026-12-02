from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any

import dash
from dash import dcc, html
from dash.dependencies import Input, Output, State
from dash.exceptions import MissingCallbackContextException

from sgt.dashboard.controller import (
    DashboardController,
    DashboardSnapshot,
    EventLogEntry,
    LifecycleStage,
)
from sgt.dashboard.figures import (
    build_error_history_figure,
    build_line_flow_figure,
    build_power_figure,
    build_residual_figure,
    build_topology_figure,
    build_trust_figure,
    build_voltage_figure,
)

UI_THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "surface_alt": "#0F172A",
        "border": "#1F2937",
        "border_strong": "#334155",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "dim": "#64748B",
        "green": "#22C55E",
        "green_text": "#4ADE80",
        "green_bg": "rgba(34, 197, 94, 0.12)",
        "green_border": "rgba(34, 197, 94, 0.35)",
        "red": "#EF4444",
        "red_text": "#F87171",
        "red_bg": "rgba(239, 68, 68, 0.14)",
        "red_border": "rgba(239, 68, 68, 0.45)",
        "amber": "#F59E0B",
        "amber_text": "#FBBF24",
        "amber_bg": "rgba(245, 158, 11, 0.14)",
        "amber_border": "rgba(245, 158, 11, 0.42)",
        "sky": "#38BDF8",
        "step_idle_bg": "#1E293B",
        "step_idle_border": "#334155",
        "chip_bg": "rgba(15, 23, 42, 0.85)",
    },
    "light": {
        "surface_alt": "#F8FAFC",
        "border": "#E2E8F0",
        "border_strong": "#CBD5E1",
        "text": "#0F172A",
        "muted": "#64748B",
        "dim": "#94A3B8",
        "green": "#16A34A",
        "green_text": "#15803D",
        "green_bg": "#F0FDF4",
        "green_border": "#BBF7D0",
        "red": "#DC2626",
        "red_text": "#B91C1C",
        "red_bg": "#FEF2F2",
        "red_border": "#FECACA",
        "amber": "#D97706",
        "amber_text": "#B45309",
        "amber_bg": "#FFFBEB",
        "amber_border": "#FDE68A",
        "sky": "#0284C7",
        "step_idle_bg": "#F1F5F9",
        "step_idle_border": "#CBD5E1",
        "chip_bg": "rgba(255, 255, 255, 0.90)",
    },
}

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

ATTACK_CONTROLS: list[tuple[str, str, str, str]] = [
    ("btn-fdi", "Voltage FDI", "Bus 2, 3", "voltage_fdi"),
    ("btn-p-fdi", "Power FDI", "Bus 2", "power_fdi"),
    ("btn-dos", "DoS Dropout", "Bus 4, 5", "dos"),
    ("btn-replay", "Replay Attack", "Bus 6, 9", "replay"),
    ("btn-cmd", "Command Spoofing", "Line 1", "command"),
]

_ATTACK_MAP: dict[str, str] = {btn_id: kind for btn_id, _lbl, _tgt, kind in ATTACK_CONTROLS}

_LOG_LEVEL_CLASS: dict[str, str] = {
    "INFO": "log-badge log-info",
    "SIMULATE": "log-badge log-simulate",
    "ALERT": "log-badge log-alert",
    "MITIGATION": "log-badge log-mitigation",
    "RECOVERY": "log-badge log-recovery",
    "RESTORED": "log-badge log-restored",
}

def _theme_pal(theme: str) -> dict[str, str]:
    return UI_THEMES["light"] if theme == "light" else UI_THEMES["dark"]


def _format_attack_targets(kinds: list[str], detected_labels: list[str]) -> str:
    if detected_labels:
        return ", ".join(detected_labels)
    kind_labels = {
        "voltage_fdi": "Voltage FDI (Bus 2, 3)",
        "power_fdi": "Power FDI (Bus 2)",
        "dos": "DoS Dropout (Bus 4, 5)",
        "replay": "Replay Attack (Bus 6, 9)",
        "command": "Command Spoofing (Line 1)",
    }
    if kinds:
        return ", ".join(kind_labels.get(k, k) for k in kinds)
    return "Anomalous SCADA telemetry"


def _kpi_card(
    card_id: str,
    title: str,
    value_id: str,
    initial_value: str,
    subtitle: str,
    subtitle_id: str | None = None,
    badge_id: str | None = None,
    initial_badge: str | None = None,
) -> html.Div:
    header_children: list[Any] = [
        html.Span(
            title,
            style={
                "fontSize": "11px",
                "fontWeight": "600",
                "color": "var(--text-secondary)",
                "textTransform": "uppercase",
                "letterSpacing": "0.05em",
            },
        )
    ]
    if badge_id:
        header_children.append(
            html.Span(
                initial_badge or "",
                id=badge_id,
                style={
                    "fontSize": "10px",
                    "fontWeight": "700",
                    "padding": "2px 8px",
                    "borderRadius": "999px",
                    "letterSpacing": "0.03em",
                },
            )
        )

    sub_kwargs: dict[str, Any] = {"id": subtitle_id} if subtitle_id else {}
    return html.Div(
        id=card_id,
        className="scada-card kpi-card",
        children=[
            html.Div(
                style={
                    "display": "flex",
                    "justifyContent": "space-between",
                    "alignItems": "center",
                    "gap": "6px",
                    "marginBottom": "6px",
                },
                children=header_children,
            ),
            html.Div(
                initial_value,
                id=value_id,
                style={
                    "fontSize": "22px",
                    "fontWeight": "700",
                    "color": "var(--text-primary)",
                    "fontVariantNumeric": "tabular-nums",
                    "lineHeight": "1.2",
                },
            ),
            html.Div(
                subtitle,
                style={
                    "fontSize": "11px",
                    "color": "var(--text-muted)",
                    "marginTop": "4px",
                },
                **sub_kwargs,
            ),
        ],
    )


def _render_status_indicator(
    snap: DashboardSnapshot,
    theme: str = "dark",
) -> tuple[html.Div, dict[str, Any]]:
    pal = _theme_pal(theme)
    stage = snap.stage
    targets = _format_attack_targets(snap.active_attack_kinds, snap.detected_attack_labels)

    if stage == LifecycleStage.ATTACK_DETECTED:
        dot_class = "status-dot-attack"
        fg, bg, border = pal["red_text"], pal["red_bg"], pal["red_border"]
        title = "ATTACK DETECTED"
        subtitle = f"{targets} · Isolation engaged"
    elif stage == LifecycleStage.THREAT_ANALYSIS:
        dot_class = "status-dot-attack"
        fg, bg, border = pal["red_text"], pal["red_bg"], pal["red_border"]
        title = "THREAT ANALYSIS ACTIVE"
        subtitle = f"{targets} · Down-weighting RTUs"
    elif stage == LifecycleStage.RECOVERY_STARTED:
        dot_class = "status-dot-recovering"
        fg, bg, border = pal["amber_text"], pal["amber_bg"], pal["amber_border"]
        title = f"RECOVERY · {snap.recovery_progress}%"
        subtitle = "WLS state reconstruction running"
    elif stage == LifecycleStage.RECOVERY_COMPLETED:
        dot_class = "status-dot-healthy"
        fg, bg, border = pal["green_text"], pal["green_bg"], pal["green_border"]
        title = "HEALTHY · RECOVERY COMPLETE"
        subtitle = "14/14 substation RTUs verified"
    elif stage == LifecycleStage.HEALTHY_RESTORED:
        dot_class = "status-dot-healthy"
        fg, bg, border = pal["green_text"], pal["green_bg"], pal["green_border"]
        title = "HEALTHY · STATE RESTORED"
        subtitle = "Grid telemetry synchronized"
    else:
        dot_class = "status-dot-healthy"
        fg, bg, border = pal["green_text"], pal["green_bg"], pal["green_border"]
        title = "NOMINAL · SECURE"
        subtitle = "14/14 RTUs aligned with AC physics"

    style: dict[str, Any] = {
        "padding": "8px 14px",
        "borderRadius": "9px",
        "backgroundColor": bg,
        "color": fg,
        "border": f"1px solid {border}",
        "display": "flex",
        "alignItems": "center",
        "minWidth": "310px",
        "justifyContent": "space-between",
        "gap": "12px",
    }
    content = html.Div(
        style={
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "space-between",
            "width": "100%",
            "gap": "12px",
        },
        children=[
            html.Div(
                style={"display": "flex", "alignItems": "center", "gap": "9px"},
                children=[
                    html.Span(className=dot_class),
                    html.Div(
                        [
                            html.Div(title, style={"fontWeight": "700", "fontSize": "12px", "letterSpacing": "0.02em"}),
                            html.Div(subtitle, style={"fontSize": "11px", "color": pal["muted"], "marginTop": "1px"}),
                        ]
                    ),
                ],
            ),
            html.Span(
                f"Tick {snap.time_step}",
                style={
                    "fontSize": "11px",
                    "fontWeight": "600",
                    "color": pal["text"],
                    "backgroundColor": pal["chip_bg"],
                    "border": f"1px solid {pal['border_strong']}",
                    "padding": "3px 8px",
                    "borderRadius": "6px",
                    "whiteSpace": "nowrap",
                    "fontVariantNumeric": "tabular-nums",
                },
            ),
        ],
    )
    return content, style


def _render_lifecycle_content(
    snap: DashboardSnapshot,
    theme: str = "dark",
) -> tuple[list[Any], str]:
    pal = _theme_pal(theme)
    active_idx = STAGE_INDEX_MAP[snap.stage]
    timeline_items: list[Any] = []

    is_alert = snap.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS}
    is_recovering = snap.stage == LifecycleStage.RECOVERY_STARTED

    for idx, (label, sublabel) in enumerate(LIFECYCLE_STEPS):
        display_label = "Threat Analysis" if idx == 1 and snap.stage == LifecycleStage.THREAT_ANALYSIS else label
        is_completed = idx < active_idx
        is_active = idx == active_idx

        circle_cls = "step-circle"
        if is_completed:
            circle_style: dict[str, Any] = {
                "backgroundColor": pal["green"],
                "color": "#FFFFFF",
                "border": f"1.5px solid {pal['green']}",
            }
            circle_text = "✓"
            title_color = pal["green_text"]
            sub_color = pal["muted"]
        elif is_active:
            if is_alert:
                accent = pal["red"]
                title_color = pal["red_text"]
                circle_cls = "step-circle step-circle-alert"
            elif is_recovering:
                accent = pal["amber"]
                title_color = pal["amber_text"]
                circle_cls = "step-circle step-circle-active"
            else:
                accent = pal["green"]
                title_color = pal["green_text"]
                circle_cls = "step-circle step-circle-active"
            circle_style = {
                "backgroundColor": accent,
                "color": "#FFFFFF",
                "border": f"1.5px solid {accent}",
            }
            circle_text = (
                "✓"
                if snap.stage in {LifecycleStage.RECOVERY_COMPLETED, LifecycleStage.HEALTHY_RESTORED}
                else str(idx + 1)
            )
            sub_color = title_color
        else:
            circle_style = {
                "backgroundColor": pal["step_idle_bg"],
                "color": pal["muted"],
                "border": f"1.5px solid {pal['step_idle_border']}",
            }
            circle_text = str(idx + 1)
            title_color = pal["muted"]
            sub_color = pal["dim"]

        timeline_items.append(
            html.Div(
                style={"display": "flex", "alignItems": "center", "gap": "8px", "whiteSpace": "nowrap"},
                children=[
                    html.Span(circle_text, className=circle_cls, style=circle_style),
                    html.Div(
                        [
                            html.Div(
                                display_label,
                                style={
                                    "fontSize": "12px",
                                    "fontWeight": "700" if is_active else "500",
                                    "color": title_color,
                                },
                            ),
                            html.Div(sublabel, style={"fontSize": "10.5px", "color": sub_color}),
                        ]
                    ),
                ],
            )
        )

        if idx < len(LIFECYCLE_STEPS) - 1:
            if idx < active_idx:
                conn_color = pal["amber"] if is_recovering and idx == 1 else pal["green"]
            else:
                conn_color = pal["border_strong"]
            timeline_items.append(
                html.Div(
                    style={
                        "flex": "1",
                        "minWidth": "16px",
                        "height": "2px",
                        "borderRadius": "2px",
                        "backgroundColor": conn_color,
                    }
                )
            )

    if is_recovering:
        bar_width = f"{snap.recovery_progress}%"
        bar_color = pal["amber"]
        bar_cls = "recovery-progress-fill recovery-progress-shimmer"
        badge_text = f"Recovering · {snap.recovery_progress}%"
        badge_fg, badge_bg, badge_border = pal["amber_text"], pal["amber_bg"], pal["amber_border"]
        panel_cls = "scada-card lifecycle-panel lifecycle-recovering"
    elif snap.stage in {LifecycleStage.RECOVERY_COMPLETED, LifecycleStage.HEALTHY_RESTORED}:
        bar_width = "100%"
        bar_color = pal["green"]
        bar_cls = "recovery-progress-fill"
        badge_text = "Restored · 100%"
        badge_fg, badge_bg, badge_border = pal["green_text"], pal["green_bg"], pal["green_border"]
        panel_cls = "scada-card lifecycle-panel"
    elif is_alert:
        bar_width = "100%"
        bar_color = pal["red"]
        bar_cls = "recovery-progress-fill recovery-progress-shimmer"
        badge_text = "Threat Active · Isolating"
        badge_fg, badge_bg, badge_border = pal["red_text"], pal["red_bg"], pal["red_border"]
        panel_cls = "scada-card lifecycle-panel lifecycle-alert"
    else:
        bar_width = "0%"
        bar_color = pal["dim"]
        bar_cls = "recovery-progress-fill"
        badge_text = "Idle · Nominal"
        badge_fg, badge_bg, badge_border = pal["muted"], pal["surface_alt"], pal["border"]
        panel_cls = "scada-card lifecycle-panel"

    children: list[Any] = [
        html.Div(
            style={
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "space-between",
                "marginBottom": "10px",
                "gap": "10px",
                "flexWrap": "wrap",
            },
            children=[
                html.Div(
                    style={"display": "flex", "alignItems": "center", "gap": "8px", "flexWrap": "wrap"},
                    children=[
                        html.Span(
                            "DEFENSE LIFECYCLE",
                            style={
                                "fontSize": "11px",
                                "fontWeight": "700",
                                "color": "var(--text-secondary)",
                                "letterSpacing": "0.06em",
                            },
                        ),
                        html.Span(
                            f"· {snap.recovery_phase_label}",
                            style={"fontSize": "12px", "fontWeight": "600", "color": "var(--text-primary)"},
                        ),
                    ],
                ),
                html.Div(
                    style={"display": "flex", "alignItems": "center", "gap": "8px"},
                    children=[
                        html.Span(
                            f"Twin V-RMSE: {snap.twin_rmse:.4f} pu",
                            style={
                                "fontSize": "11px",
                                "fontWeight": "600",
                                "color": pal["muted"],
                                "fontVariantNumeric": "tabular-nums",
                            },
                        ),
                        html.Span(
                            badge_text,
                            style={
                                "fontSize": "11px",
                                "fontWeight": "700",
                                "padding": "2px 9px",
                                "borderRadius": "999px",
                                "color": badge_fg,
                                "backgroundColor": badge_bg,
                                "border": f"1px solid {badge_border}",
                            },
                        ),
                    ],
                ),
            ],
        ),
        html.Div(
            style={
                "display": "flex",
                "alignItems": "center",
                "gap": "8px",
                "marginBottom": "10px",
                "overflowX": "auto",
                "paddingBottom": "2px",
            },
            children=timeline_items,
        ),
        html.Div(
            className="recovery-progress-track",
            children=html.Div(className=bar_cls, style={"width": bar_width, "backgroundColor": bar_color}),
        ),
    ]
    return children, panel_cls


def _render_event_log(entries: list[EventLogEntry]) -> list[html.Div]:
    return [
        html.Div(
            className="log-row",
            children=[
                html.Span(f"[{entry.timestamp}]", className="log-ts"),
                html.Span(
                    entry.level,
                    className=_LOG_LEVEL_CLASS.get(entry.level, "log-badge log-info"),
                ),
                html.Span(entry.message, className="log-msg"),
            ],
        )
        for entry in entries
    ]


def _graph_card(
    title: str,
    graph_id: str,
    figure: dict[str, Any],
    height: str = "290px",
    tag: str | None = None,
) -> html.Div:
    header: list[Any] = [
        html.Div(
            title,
            style={
                "fontSize": "13px",
                "fontWeight": "600",
                "color": "var(--text-primary)",
            },
        )
    ]
    if tag:
        header.append(
            html.Span(
                tag,
                style={
                    "fontSize": "10.5px",
                    "fontWeight": "600",
                    "color": "var(--text-secondary)",
                    "backgroundColor": "var(--bg-card-elev)",
                    "border": "1px solid var(--border-subtle)",
                    "padding": "2px 8px",
                    "borderRadius": "999px",
                },
            )
        )
    return html.Div(
        className="scada-card graph-card",
        children=[
            html.Div(
                style={
                    "display": "flex",
                    "justifyContent": "space-between",
                    "alignItems": "center",
                    "gap": "8px",
                    "marginBottom": "6px",
                    "flexWrap": "wrap",
                },
                children=header,
            ),
            dcc.Graph(
                id=graph_id,
                figure=figure,
                style={"height": height},
                config={"displayModeBar": False, "responsive": True},
            ),
        ],
    )


controller = DashboardController()
_initial_snapshot = controller.step()

ASSETS_DIR = str(Path(__file__).resolve().parent / "assets")
app = dash.Dash(
    __name__,
    assets_folder=ASSETS_DIR,
    title="Secure Digital Twin — SCADA Control Room",
)
server = app.server

_ui_lock = threading.Lock()
_last_tick_at = 0.0
_cached_snapshot: DashboardSnapshot = _initial_snapshot


def healthz() -> tuple[str, int]:
    """Lightweight health check endpoint for cloud deployment probes."""
    return "ok", 200


server.add_url_rule("/healthz", view_func=healthz)


def _compute_integrity_visuals(
    snap: DashboardSnapshot,
    pal: dict[str, str],
) -> tuple[float, int, str, str, dict[str, str], str, dict[str, str]]:
    avg_trust = float(snap.bus_trust.mean())
    trusted_count = int((snap.bus_trust >= 0.7).sum())

    if snap.stage in {LifecycleStage.ATTACK_DETECTED, LifecycleStage.THREAT_ANALYSIS} or avg_trust < 0.70:
        trust_color = pal["red_text"]
        badge_text = "Isolating"
        badge_style = {
            "fontSize": "10px",
            "fontWeight": "700",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": pal["red_bg"],
            "color": pal["red_text"],
            "border": f"1px solid {pal['red_border']}",
        }
        card_cls = "scada-card kpi-card card-alert-pulse"
        card_style = {"borderColor": pal["red"]}
    elif snap.stage == LifecycleStage.RECOVERY_STARTED or avg_trust < 0.90:
        trust_color = pal["amber_text"]
        badge_text = "Recovering"
        badge_style = {
            "fontSize": "10px",
            "fontWeight": "700",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": pal["amber_bg"],
            "color": pal["amber_text"],
            "border": f"1px solid {pal['amber_border']}",
        }
        card_cls = "scada-card kpi-card card-recovering-pulse"
        card_style = {"borderColor": pal["amber"]}
    elif snap.stage in {LifecycleStage.RECOVERY_COMPLETED, LifecycleStage.HEALTHY_RESTORED}:
        trust_color = pal["green_text"]
        badge_text = "Protected"
        badge_style = {
            "fontSize": "10px",
            "fontWeight": "700",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": pal["green_bg"],
            "color": pal["green_text"],
            "border": f"1px solid {pal['green_border']}",
        }
        card_cls = "scada-card kpi-card"
        card_style = {"borderColor": pal["green_border"]}
    else:
        trust_color = pal["green_text"]
        badge_text = "Nominal"
        badge_style = {
            "fontSize": "10px",
            "fontWeight": "700",
            "padding": "2px 8px",
            "borderRadius": "999px",
            "backgroundColor": pal["green_bg"],
            "color": pal["green_text"],
            "border": f"1px solid {pal['green_border']}",
        }
        card_cls = "scada-card kpi-card"
        card_style = {"borderColor": pal["border"]}

    return avg_trust, trusted_count, trust_color, badge_text, badge_style, card_cls, card_style


def _build_dashboard_payload(snap: DashboardSnapshot, theme: str = "dark") -> tuple[Any, ...]:
    active_theme = "light" if theme == "light" else "dark"
    pal = _theme_pal(active_theme)

    topology_fig = build_topology_figure(snap, theme=active_theme)
    v_fig = build_voltage_figure(snap, theme=active_theme)
    p_fig = build_power_figure(snap, theme=active_theme)
    line_fig = build_line_flow_figure(snap, theme=active_theme)
    trust_fig = build_trust_figure(snap, theme=active_theme)
    res_fig = build_residual_figure(snap, theme=active_theme)
    rmse_fig = build_error_history_figure(snap, theme=active_theme)

    status_content, status_style = _render_status_indicator(snap, theme=active_theme)
    lifecycle_children, lifecycle_cls = _render_lifecycle_content(snap, theme=active_theme)
    event_log_children = _render_event_log(snap.event_log)

    avg_trust, trusted_count, trust_color, badge_text, badge_style, trust_card_cls, trust_card_style = (
        _compute_integrity_visuals(snap, pal)
    )

    if snap.peak_line_load > 85.0:
        line_color = pal["red_text"]
        line_card_style = {"borderColor": pal["red_border"]}
    elif snap.peak_line_load > 65.0:
        line_color = pal["amber_text"]
        line_card_style = {"borderColor": pal["amber_border"]}
    else:
        line_color = pal["text"]
        line_card_style = {"borderColor": pal["border"]}

    temp_color = pal["red_text"] if snap.trafo_temp > 75.0 else (pal["amber_text"] if snap.trafo_temp > 60.0 else pal["text"])

    return (
        topology_fig,
        v_fig,
        p_fig,
        line_fig,
        trust_fig,
        res_fig,
        rmse_fig,
        status_content,
        status_style,
        lifecycle_children,
        lifecycle_cls,
        event_log_children,
        f"{snap.total_load_p:.1f} MW",
        f"{snap.total_gen_p:.1f} MW",
        f"{snap.total_load_q:.1f} MVAr",
        f"{snap.peak_line_load:.1f}% (L{snap.peak_line_idx})",
        f"Congestion bottleneck · L{snap.peak_line_idx}",
        {"fontSize": "22px", "fontWeight": "700", "color": line_color, "fontVariantNumeric": "tabular-nums", "lineHeight": "1.2"},
        line_card_style,
        f"{snap.trafo_temp:.1f} °C",
        {"fontSize": "22px", "fontWeight": "700", "color": temp_color, "fontVariantNumeric": "tabular-nums", "lineHeight": "1.2"},
        f"{avg_trust:.2f}",
        {"fontSize": "22px", "fontWeight": "700", "color": trust_color, "fontVariantNumeric": "tabular-nums", "lineHeight": "1.2"},
        f"{trusted_count}/{len(snap.bus_trust)} buses trusted",
        badge_text,
        badge_style,
        trust_card_cls,
        trust_card_style,
    )


def build_layout() -> html.Div:
    """Construct the SCADA / SOC digital twin dashboard layout."""
    snap = _cached_snapshot
    init_status_content, init_status_style = _render_status_indicator(snap, theme="dark")
    init_lifecycle_children, init_lifecycle_cls = _render_lifecycle_content(snap, theme="dark")

    return html.Div(
        id="dashboard-shell",
        className="dashboard-shell theme-dark",
        children=[
            dcc.Store(id="theme-store", data="dark"),
            dcc.Store(id="active-tab", data="overview"),
            dcc.Interval(id="interval-component", interval=2000, n_intervals=0, disabled=False),
            html.Div(
                className="scada-container",
                children=[
                    # Header Row
                    html.Div(
                        className="scada-header",
                        children=[
                            html.Div(
                                [
                                    html.Div(
                                        style={"display": "flex", "alignItems": "center", "gap": "10px", "flexWrap": "wrap"},
                                        children=[
                                            html.H1(
                                                "Secure Digital Twin — SCADA / SOC Control Room",
                                                style={
                                                    "margin": "0",
                                                    "fontSize": "20px",
                                                    "fontWeight": "700",
                                                    "color": "var(--text-primary)",
                                                    "letterSpacing": "-0.02em",
                                                },
                                            ),
                                            html.Span(
                                                "IEEE 14-BUS",
                                                style={
                                                    "fontSize": "10.5px",
                                                    "fontWeight": "700",
                                                    "padding": "2px 8px",
                                                    "borderRadius": "999px",
                                                    "backgroundColor": "rgba(56, 189, 248, 0.14)",
                                                    "color": "#38BDF8",
                                                    "border": "1px solid rgba(56, 189, 248, 0.35)",
                                                },
                                            ),
                                        ],
                                    ),
                                    html.Div(
                                        "Autonomous Attack Detection · Trust-Weighted WLS State Reconstruction · Live Grid Resilience",
                                        style={"color": "var(--text-secondary)", "fontSize": "12px", "marginTop": "3px"},
                                    ),
                                ]
                            ),
                            html.Div(
                                style={"display": "flex", "alignItems": "center", "gap": "10px", "flexWrap": "wrap"},
                                children=[
                                    html.Button(
                                        id="btn-theme",
                                        n_clicks=0,
                                        className="ctrl-btn",
                                        children=[html.Span("☀"), html.Span("Light Mode")],
                                    ),
                                    html.Div(
                                        id="status-indicator",
                                        style=init_status_style,
                                        children=init_status_content,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    # Simulation & Attack Control Bar
                    html.Div(
                        className="scada-card control-bar",
                        children=[
                            html.Div(
                                style={"display": "flex", "alignItems": "center", "gap": "8px", "flexWrap": "wrap"},
                                children=[
                                    html.Span(
                                        "SIMULATE ATTACK",
                                        style={
                                            "fontSize": "11px",
                                            "fontWeight": "700",
                                            "color": "var(--text-secondary)",
                                            "letterSpacing": "0.06em",
                                            "marginRight": "2px",
                                        },
                                    ),
                                    *[
                                        html.Button(
                                            id=btn_id,
                                            n_clicks=0,
                                            className="attack-pill",
                                            children=[
                                                html.Span(label),
                                                html.Span(target, className="attack-pill-badge"),
                                            ],
                                        )
                                        for btn_id, label, target, _kind in ATTACK_CONTROLS
                                    ],
                                ],
                            ),
                            html.Div(
                                style={"display": "flex", "alignItems": "center", "gap": "8px", "flexWrap": "wrap"},
                                children=[
                                    html.Div(
                                        className="intensity-group",
                                        children=[
                                            html.Span(
                                                "INTENSITY",
                                                style={
                                                    "fontSize": "10.5px",
                                                    "fontWeight": "700",
                                                    "color": "var(--text-secondary)",
                                                    "padding": "0 6px",
                                                    "letterSpacing": "0.05em",
                                                },
                                            ),
                                            dcc.RadioItems(
                                                id="intensity-select",
                                                className="intensity-radio",
                                                inline=True,
                                                value="severe",
                                                options=[
                                                    {"label": "Low", "value": "low"},
                                                    {"label": "Medium", "value": "medium"},
                                                    {"label": "Severe", "value": "severe"},
                                                ],
                                            ),
                                        ],
                                    ),
                                    html.Button(
                                        id="btn-pause",
                                        n_clicks=0,
                                        className="ctrl-btn",
                                        children=[html.Span("⏸"), html.Span("Pause")],
                                    ),
                                    html.Button(
                                        id="btn-reset",
                                        n_clicks=0,
                                        className="ctrl-btn ctrl-btn-reset",
                                        children=[html.Span("↺"), html.Span("Reset to Nominal")],
                                    ),
                                ],
                            ),
                        ],
                    ),
                    # Autonomous Defense Lifecycle Strip
                    html.Div(
                        id="lifecycle-panel",
                        className=init_lifecycle_cls,
                        children=init_lifecycle_children,
                    ),
                    # Reactive KPI Cards Grid
                    html.Div(
                        className="kpi-grid",
                        children=[
                            _kpi_card("kpi-card-load", "Total Active Load", "kpi-load", f"{snap.total_load_p:.1f} MW", "Demand across 14 buses"),
                            _kpi_card("kpi-card-gen", "Total Generation", "kpi-gen", f"{snap.total_gen_p:.1f} MW", "Slack + Gen dispatch"),
                            _kpi_card("kpi-card-q", "Reactive Power", "kpi-q", f"{snap.total_load_q:.1f} MVAr", "Grid var consumption"),
                            _kpi_card(
                                "kpi-card-line",
                                "Peak Line Loading",
                                "kpi-line",
                                f"{snap.peak_line_load:.1f}% (L{snap.peak_line_idx})",
                                f"Congestion bottleneck · L{snap.peak_line_idx}",
                                subtitle_id="kpi-line-sub",
                            ),
                            _kpi_card("kpi-card-temp", "Transformer Temp", "kpi-temp", f"{snap.trafo_temp:.1f} °C", "Thermal loading index"),
                            _kpi_card(
                                "kpi-card-trust",
                                "System Integrity",
                                "kpi-trust",
                                f"{float(snap.bus_trust.mean()):.2f}",
                                f"{int((snap.bus_trust >= 0.7).sum())}/{len(snap.bus_trust)} buses trusted",
                                subtitle_id="kpi-trust-sub",
                                badge_id="kpi-trust-badge",
                                initial_badge="Nominal",
                            ),
                        ],
                    ),
                    # Compact Above-the-Fold Tab Bar
                    html.Div(
                        className="tab-bar",
                        children=[
                            html.Div(
                                className="tab-pills",
                                children=[
                                    html.Button(
                                        id="tab-overview",
                                        n_clicks=0,
                                        className="tab-btn tab-btn-active",
                                        children=[html.Span("Overview & Topology")],
                                    ),
                                    html.Button(
                                        id="tab-telemetry",
                                        n_clicks=0,
                                        className="tab-btn",
                                        children=[html.Span("Deep Telemetry")],
                                    ),
                                ],
                            ),
                            html.Span(
                                id="stream-status-pill",
                                children="● Live Stream · 2.0s tick",
                                style={
                                    "fontSize": "11.5px",
                                    "fontWeight": "600",
                                    "color": "#4ADE80",
                                    "backgroundColor": "rgba(34, 197, 94, 0.12)",
                                    "border": "1px solid rgba(34, 197, 94, 0.30)",
                                    "padding": "5px 11px",
                                    "borderRadius": "999px",
                                },
                            ),
                        ],
                    ),
                    # Tab 1: Overview & Topology (always mounted in DOM)
                    html.Div(
                        id="overview-pane",
                        style={"display": "block"},
                        children=[
                            html.Div(
                                className="overview-top-grid",
                                children=[
                                    _graph_card(
                                        "IEEE 14-Bus Grid Topology",
                                        "topology-graph",
                                        build_topology_figure(snap, theme="dark"),
                                        height="335px",
                                        tag="14 Buses · 20 Branches · Hover for Live State",
                                    ),
                                    html.Div(
                                        className="scada-card event-log-card",
                                        children=[
                                            html.Div(
                                                style={
                                                    "display": "flex",
                                                    "justifyContent": "space-between",
                                                    "alignItems": "center",
                                                    "marginBottom": "8px",
                                                    "gap": "8px",
                                                },
                                                children=[
                                                    html.Div(
                                                        "Live Security & Mitigation Event Log",
                                                        style={"fontSize": "13px", "fontWeight": "600", "color": "var(--text-primary)"},
                                                    ),
                                                    html.Span(
                                                        "SOC AUDIT STREAM",
                                                        style={
                                                            "fontSize": "10px",
                                                            "fontWeight": "700",
                                                            "color": "#38BDF8",
                                                            "backgroundColor": "rgba(56, 189, 248, 0.14)",
                                                            "border": "1px solid rgba(56, 189, 248, 0.30)",
                                                            "padding": "2px 8px",
                                                            "borderRadius": "999px",
                                                        },
                                                    ),
                                                ],
                                            ),
                                            html.Div(
                                                id="event-log-list",
                                                className="event-log-box",
                                                children=_render_event_log(snap.event_log),
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                            html.Div(
                                className="two-col-grid",
                                children=[
                                    _graph_card(
                                        "Sensor Trust Scores [0, 1]",
                                        "trust-graph",
                                        build_trust_figure(snap, theme="dark"),
                                        height="265px",
                                        tag="Down-weight < 0.7 · Isolate < 0.3",
                                    ),
                                    _graph_card(
                                        "SCADA Telemetry vs. Digital Twin Error (Composite RMSE)",
                                        "rmse-graph",
                                        build_error_history_figure(snap, theme="dark"),
                                        height="265px",
                                        tag="Live Rolling Baseline",
                                    ),
                                ],
                            ),
                        ],
                    ),
                    # Tab 2: Deep Telemetry (always mounted in DOM for seamless callback updates)
                    html.Div(
                        id="telemetry-pane",
                        style={"display": "none"},
                        children=[
                            html.Div(
                                className="two-col-grid",
                                children=[
                                    _graph_card(
                                        "Bus Voltage Profile (pu)",
                                        "voltage-graph",
                                        build_voltage_figure(snap, theme="dark"),
                                        height="300px",
                                    ),
                                    _graph_card(
                                        "Bus Power Injections (MW & MVAr)",
                                        "power-graph",
                                        build_power_figure(snap, theme="dark"),
                                        height="300px",
                                    ),
                                    _graph_card(
                                        "Transmission Line Power Flows (MW)",
                                        "line-graph",
                                        build_line_flow_figure(snap, theme="dark"),
                                        height="300px",
                                    ),
                                    _graph_card(
                                        "Physical Consistency Residuals (Normalized to Threshold)",
                                        "residual-graph",
                                        build_residual_figure(snap, theme="dark"),
                                        height="300px",
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )


app.layout = build_layout()


def _triggered_prop_ids() -> list[str]:
    """Return triggered component IDs, safely returning [] outside live requests."""
    try:
        triggered = dash.callback_context.triggered or []
    except MissingCallbackContextException:
        return []
    return [t.get("prop_id", "").split(".")[0] for t in triggered]


@app.callback(
    [
        Output("active-tab", "data"),
        Output("tab-overview", "className"),
        Output("tab-telemetry", "className"),
        Output("overview-pane", "style"),
        Output("telemetry-pane", "style"),
    ],
    [Input("tab-overview", "n_clicks"), Input("tab-telemetry", "n_clicks")],
    [State("active-tab", "data")],
    prevent_initial_call=True,
)
def switch_tab(_ov_clicks: int, _tel_clicks: int, current_tab: str) -> tuple[str, str, str, dict[str, str], dict[str, str]]:
    """Toggle between Overview & Topology and Deep Telemetry panels."""
    triggered_ids = _triggered_prop_ids()
    if "tab-telemetry" in triggered_ids:
        target = "telemetry"
    elif "tab-overview" in triggered_ids:
        target = "overview"
    else:
        target = current_tab or "overview"

    is_overview = target == "overview"
    return (
        target,
        "tab-btn tab-btn-active" if is_overview else "tab-btn",
        "tab-btn tab-btn-active" if not is_overview else "tab-btn",
        {"display": "block"} if is_overview else {"display": "none"},
        {"display": "none"} if is_overview else {"display": "block"},
    )


app.clientside_callback(  # type: ignore[no-untyped-call]
    """
    function(activeTab) {
        setTimeout(function() {
            window.dispatchEvent(new Event('resize'));
        }, 60);
        return window.dash_clientside.no_update;
    }
    """,
    Output("active-tab", "clear_data"),
    Input("active-tab", "data"),
    prevent_initial_call=True,
)


@app.callback(
    [
        Output("theme-store", "data"),
        Output("dashboard-shell", "className"),
        Output("btn-theme", "children"),
    ],
    Input("btn-theme", "n_clicks"),
    State("theme-store", "data"),
    prevent_initial_call=True,
)
def toggle_theme(_n_clicks: int, current_theme: str) -> tuple[str, str, list[Any]]:
    """Switch between SCADA dark mode and clean light mode."""
    next_theme = "light" if current_theme == "dark" else "dark"
    shell_cls = f"dashboard-shell theme-{next_theme}"
    btn_children = (
        [html.Span("🌙"), html.Span("Dark Mode")]
        if next_theme == "light"
        else [html.Span("☀"), html.Span("Light Mode")]
    )
    return next_theme, shell_cls, btn_children


@app.callback(
    [
        Output("interval-component", "disabled"),
        Output("btn-pause", "children"),
        Output("btn-pause", "className"),
        Output("stream-status-pill", "children"),
        Output("stream-status-pill", "style"),
    ],
    Input("btn-pause", "n_clicks"),
    State("interval-component", "disabled"),
    prevent_initial_call=True,
)
def toggle_pause(_n_clicks: int, currently_disabled: bool) -> tuple[bool, list[Any], str, str, dict[str, str]]:
    """Pause or resume the live simulation tick interval."""
    now_paused = not bool(currently_disabled)
    if now_paused:
        return (
            True,
            [html.Span("▶"), html.Span("Resume")],
            "ctrl-btn ctrl-btn-pause-active",
            "⏸ Stream Paused",
            {
                "fontSize": "11.5px",
                "fontWeight": "600",
                "color": "#FBBF24",
                "backgroundColor": "rgba(245, 158, 11, 0.14)",
                "border": "1px solid rgba(245, 158, 11, 0.40)",
                "padding": "5px 11px",
                "borderRadius": "999px",
            },
        )
    return (
        False,
        [html.Span("⏸"), html.Span("Pause")],
        "ctrl-btn",
        "● Live Stream · 2.0s tick",
        {
            "fontSize": "11.5px",
            "fontWeight": "600",
            "color": "#4ADE80",
            "backgroundColor": "rgba(34, 197, 94, 0.12)",
            "border": "1px solid rgba(34, 197, 94, 0.30)",
            "padding": "5px 11px",
            "borderRadius": "999px",
        },
    )


@app.callback(
    [
        Output("topology-graph", "figure"),
        Output("voltage-graph", "figure"),
        Output("power-graph", "figure"),
        Output("line-graph", "figure"),
        Output("trust-graph", "figure"),
        Output("residual-graph", "figure"),
        Output("rmse-graph", "figure"),
        Output("status-indicator", "children"),
        Output("status-indicator", "style"),
        Output("lifecycle-panel", "children"),
        Output("lifecycle-panel", "className"),
        Output("event-log-list", "children"),
        Output("kpi-load", "children"),
        Output("kpi-gen", "children"),
        Output("kpi-q", "children"),
        Output("kpi-line", "children"),
        Output("kpi-line-sub", "children"),
        Output("kpi-line", "style"),
        Output("kpi-card-line", "style"),
        Output("kpi-temp", "children"),
        Output("kpi-temp", "style"),
        Output("kpi-trust", "children"),
        Output("kpi-trust", "style"),
        Output("kpi-trust-sub", "children"),
        Output("kpi-trust-badge", "children"),
        Output("kpi-trust-badge", "style"),
        Output("kpi-card-trust", "className"),
        Output("kpi-card-trust", "style"),
    ],
    [
        Input("interval-component", "n_intervals"),
        Input("btn-fdi", "n_clicks"),
        Input("btn-p-fdi", "n_clicks"),
        Input("btn-dos", "n_clicks"),
        Input("btn-replay", "n_clicks"),
        Input("btn-cmd", "n_clicks"),
        Input("btn-reset", "n_clicks"),
        Input("theme-store", "data"),
    ],
    [State("intensity-select", "value")],
    prevent_initial_call=True,
)
def update_dashboard(
    n_intervals: int,
    _btn_fdi: int = 0,
    _btn_p_fdi: int = 0,
    _btn_dos: int = 0,
    _btn_replay: int = 0,
    _btn_cmd: int = 0,
    _btn_reset: int = 0,
    theme: str = "dark",
    intensity: str = "severe",
) -> tuple[Any, ...]:
    """Advance the simulation step or handle user controls and refresh all dashboard views."""
    global _last_tick_at, _cached_snapshot
    _ = n_intervals

    triggered_ids = _triggered_prop_ids()
    attack_triggers = [tid for tid in triggered_ids if tid in _ATTACK_MAP]
    is_reset = "btn-reset" in triggered_ids
    is_theme_only = triggered_ids == ["theme-store"]

    if is_theme_only:
        with _ui_lock:
            snap = _cached_snapshot
        return _build_dashboard_payload(snap, theme=theme)

    if attack_triggers or is_reset:
        with _ui_lock:
            if is_reset:
                controller.reset()
            else:
                for tid in attack_triggers:
                    controller.trigger_attack(_ATTACK_MAP[tid], intensity=intensity or "severe")
            snap = controller.step()
            _cached_snapshot = snap
            _last_tick_at = time.monotonic()
        return _build_dashboard_payload(snap, theme=theme)

    # Drop overlapping interval ticks on constrained hosts rather than queuing worker threads.
    if triggered_ids == ["interval-component"]:
        if not _ui_lock.acquire(blocking=False):
            return (dash.no_update,) * 28
        try:
            now = time.monotonic()
            if (now - _last_tick_at) < 0.7:
                return (dash.no_update,) * 28
            snap = controller.step()
            _cached_snapshot = snap
            _last_tick_at = time.monotonic()
        finally:
            _ui_lock.release()
        return _build_dashboard_payload(snap, theme=theme)

    with _ui_lock:
        snap = controller.step()
        _cached_snapshot = snap
        _last_tick_at = time.monotonic()
    return _build_dashboard_payload(snap, theme=theme)


def run_app() -> None:
    """Start the Dash development or containerized web server."""
    port = int(os.environ.get("PORT", "8050"))
    host = os.environ.get("HOST", "0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
    app.run(debug=False, host=host, port=port)


if __name__ == "__main__":
    run_app()
