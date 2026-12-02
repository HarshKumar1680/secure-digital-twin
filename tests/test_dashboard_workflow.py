import numpy as np

from sgt.dashboard.app import app, server, update_dashboard
from sgt.dashboard.controller import DashboardController, LifecycleStage
from sgt.dashboard.figures import (
    build_error_history_figure,
    build_line_flow_figure,
    build_power_figure,
    build_residual_figure,
    build_topology_figure,
    build_trust_figure,
    build_voltage_figure,
)


def _find_callback(deps: list[dict[str, object]], target_id: str) -> dict[str, object]:
    for cb in deps:
        output_str = str(cb["output"])
        if f"{target_id}." in output_str:
            return cb
    raise AssertionError(f"Callback targeting {target_id!r} not found")


def _parse_outputs(cb: dict[str, object]) -> list[dict[str, str]]:
    raw = str(cb["output"]).strip(".")
    return [
        {"id": item.split(".")[0], "property": item.split(".")[1]}
        for item in raw.split("...")
    ]


def test_dashboard_starts_healthy_with_live_baseline() -> None:
    ctrl = DashboardController()
    snap = ctrl.step()
    assert len(snap.history_time) >= ctrl.INITIAL_BASELINE_STEPS
    assert len(snap.history_scada_error) == len(snap.history_time)
    assert len(snap.history_twin_error) == len(snap.history_time)
    assert len(snap.event_log) >= 1
    assert snap.event_log[-1].level == "INFO"

    for _ in range(9):
        snap = ctrl.step()
        assert snap.stage == LifecycleStage.NORMAL
        assert np.min(snap.bus_trust) == 1.0
        assert np.min(snap.line_trust) == 1.0
        assert snap.twin_rmse < 0.01


def test_autonomous_attack_detection_and_recovery_workflow() -> None:
    for kind in ["voltage_fdi", "power_fdi", "dos", "replay", "command"]:
        ctrl = DashboardController()
        ctrl.trigger_attack(kind, intensity="severe")

        observed_stages: list[LifecycleStage] = []
        observed_log_levels: set[str] = set()
        progress_values: list[int] = []
        min_twin_rmse_during_attack = 0.0

        for _ in range(25):
            snap = ctrl.step()
            observed_stages.append(snap.stage)
            observed_log_levels.update(entry.level for entry in snap.event_log)
            if snap.stage == LifecycleStage.THREAT_ANALYSIS:
                min_twin_rmse_during_attack = max(min_twin_rmse_during_attack, snap.twin_rmse)
            if snap.stage == LifecycleStage.RECOVERY_STARTED:
                progress_values.append(snap.recovery_progress)
            if snap.stage == LifecycleStage.HEALTHY_RESTORED:
                break

        assert LifecycleStage.ATTACK_DETECTED in observed_stages
        assert LifecycleStage.THREAT_ANALYSIS in observed_stages
        assert LifecycleStage.RECOVERY_STARTED in observed_stages
        assert LifecycleStage.RECOVERY_COMPLETED in observed_stages
        assert observed_stages[-1] == LifecycleStage.HEALTHY_RESTORED
        assert {"SIMULATE", "ALERT", "RECOVERY", "RESTORED"}.issubset(observed_log_levels)
        assert min_twin_rmse_during_attack < 0.02
        assert progress_values == sorted(progress_values)
        assert progress_values[0] < progress_values[-1]
        assert np.min(ctrl.bus_trust.scores) >= 0.95
        assert np.min(ctrl.line_trust.scores) >= 0.95


def test_second_attack_mid_recovery_restarts_and_recovers() -> None:
    ctrl = DashboardController()
    ctrl.trigger_attack("voltage_fdi")

    for _ in range(8):
        snap = ctrl.step()
        if snap.stage == LifecycleStage.RECOVERY_STARTED:
            break

    ctrl.trigger_attack("dos")
    stages: list[LifecycleStage] = []
    for _ in range(25):
        snap = ctrl.step()
        stages.append(snap.stage)
        if snap.stage == LifecycleStage.HEALTHY_RESTORED:
            break

    assert LifecycleStage.ATTACK_DETECTED in stages
    assert stages[-1] == LifecycleStage.HEALTHY_RESTORED


def test_attack_intensity_profiles_scale_impact() -> None:
    peak_errors: dict[str, float] = {}
    for level in ["low", "medium", "severe"]:
        ctrl = DashboardController()
        ctrl.trigger_attack("voltage_fdi", intensity=level)
        snap = ctrl.step()
        peak_errors[level] = snap.scada_rmse

    assert peak_errors["low"] < peak_errors["medium"] < peak_errors["severe"]


def test_dashboard_figures_themes_and_callback_render() -> None:
    ctrl = DashboardController()
    snap = ctrl.step()

    dark_figs = [
        build_topology_figure(snap, theme="dark"),
        build_voltage_figure(snap, theme="dark"),
        build_power_figure(snap, theme="dark"),
        build_line_flow_figure(snap, theme="dark"),
        build_trust_figure(snap, theme="dark"),
        build_residual_figure(snap, theme="dark"),
        build_error_history_figure(snap, theme="dark"),
    ]
    light_figs = [
        build_topology_figure(snap, theme="light"),
        build_voltage_figure(snap, theme="light"),
        build_power_figure(snap, theme="light"),
        build_line_flow_figure(snap, theme="light"),
        build_trust_figure(snap, theme="light"),
        build_residual_figure(snap, theme="light"),
        build_error_history_figure(snap, theme="light"),
    ]

    assert all(len(fig["data"]) >= 1 for fig in dark_figs)
    assert all(fig["layout"]["paper_bgcolor"] == "#111827" for fig in dark_figs)
    assert all(fig["layout"]["paper_bgcolor"] == "#FFFFFF" for fig in light_figs)
    assert app.layout is not None

    callback_output = update_dashboard(1)
    assert len(callback_output) == 28


def test_wsgi_server_health_and_controls_roundtrip() -> None:
    client = server.test_client()
    health_resp = client.get("/healthz")
    assert health_resp.status_code == 200
    assert health_resp.data == b"ok"

    index_resp = client.get("/")
    assert index_resp.status_code == 200

    css_resp = client.get("/assets/styles.css")
    assert css_resp.status_code == 200
    assert b"attack-pill" in css_resp.data
    assert b"theme-dark" in css_resp.data

    deps = client.get("/_dash-dependencies").get_json()
    telemetry_cb = _find_callback(deps, "topology-graph")
    telemetry_outputs = _parse_outputs(telemetry_cb)

    def _build_telemetry_inputs(active_id: str) -> list[dict[str, object]]:
        return [
            {"id": "interval-component", "property": "n_intervals", "value": 1},
            {"id": "btn-fdi", "property": "n_clicks", "value": 1 if active_id == "btn-fdi" else 0},
            {"id": "btn-p-fdi", "property": "n_clicks", "value": 1 if active_id == "btn-p-fdi" else 0},
            {"id": "btn-dos", "property": "n_clicks", "value": 1 if active_id == "btn-dos" else 0},
            {"id": "btn-replay", "property": "n_clicks", "value": 1 if active_id == "btn-replay" else 0},
            {"id": "btn-cmd", "property": "n_clicks", "value": 1 if active_id == "btn-cmd" else 0},
            {"id": "btn-reset", "property": "n_clicks", "value": 1 if active_id == "btn-reset" else 0},
            {"id": "theme-store", "property": "data", "value": "dark"},
        ]

    for btn_id in ["btn-fdi", "btn-p-fdi", "btn-dos", "btn-replay", "btn-cmd"]:
        click_resp = client.post(
            "/_dash-update-component",
            json={
                "output": telemetry_cb["output"],
                "outputs": telemetry_outputs,
                "inputs": _build_telemetry_inputs(btn_id),
                "state": [{"id": "intensity-select", "property": "value", "value": "severe"}],
                "changedPropIds": [f"{btn_id}.n_clicks"],
            },
        )
        assert click_resp.status_code == 200
        click_data = click_resp.get_json()["response"]
        assert click_data["kpi-trust-badge"]["children"] == "Isolating"
        assert "card-alert-pulse" in click_data["kpi-card-trust"]["className"]

    # Reset button restores nominal baseline immediately
    reset_resp = client.post(
        "/_dash-update-component",
        json={
            "output": telemetry_cb["output"],
            "outputs": telemetry_outputs,
            "inputs": _build_telemetry_inputs("btn-reset"),
            "state": [{"id": "intensity-select", "property": "value", "value": "severe"}],
            "changedPropIds": ["btn-reset.n_clicks"],
        },
    )
    assert reset_resp.status_code == 200
    reset_data = reset_resp.get_json()["response"]
    assert reset_data["kpi-trust-badge"]["children"] == "Nominal"

    # Theme toggle switches dark <-> light cleanly
    theme_cb = _find_callback(deps, "theme-store")
    theme_resp = client.post(
        "/_dash-update-component",
        json={
            "output": theme_cb["output"],
            "outputs": _parse_outputs(theme_cb),
            "inputs": [{"id": "btn-theme", "property": "n_clicks", "value": 1}],
            "state": [{"id": "theme-store", "property": "data", "value": "dark"}],
            "changedPropIds": ["btn-theme.n_clicks"],
        },
    )
    assert theme_resp.status_code == 200
    theme_data = theme_resp.get_json()["response"]
    assert theme_data["theme-store"]["data"] == "light"
    assert theme_data["dashboard-shell"]["className"] == "dashboard-shell theme-light"

    # Pause button disables the interval timer
    pause_cb = _find_callback(deps, "interval-component")
    pause_resp = client.post(
        "/_dash-update-component",
        json={
            "output": pause_cb["output"],
            "outputs": _parse_outputs(pause_cb),
            "inputs": [{"id": "btn-pause", "property": "n_clicks", "value": 1}],
            "state": [{"id": "interval-component", "property": "disabled", "value": False}],
            "changedPropIds": ["btn-pause.n_clicks"],
        },
    )
    assert pause_resp.status_code == 200
    assert pause_resp.get_json()["response"]["interval-component"]["disabled"] is True

    # Tab switch toggles visible pane without unmounting graphs
    tab_cb = _find_callback(deps, "overview-pane")
    tab_resp = client.post(
        "/_dash-update-component",
        json={
            "output": tab_cb["output"],
            "outputs": _parse_outputs(tab_cb),
            "inputs": [
                {"id": "tab-overview", "property": "n_clicks", "value": 0},
                {"id": "tab-telemetry", "property": "n_clicks", "value": 1},
            ],
            "state": [{"id": "active-tab", "property": "data", "value": "overview"}],
            "changedPropIds": ["tab-telemetry.n_clicks"],
        },
    )
    assert tab_resp.status_code == 200
    tab_data = tab_resp.get_json()["response"]
    assert tab_data["telemetry-pane"]["style"] == {"display": "block"}
    assert tab_data["overview-pane"]["style"] == {"display": "none"}
