import numpy as np

from sgt.dashboard.app import app, server, update_dashboard
from sgt.dashboard.controller import DashboardController, LifecycleStage
from sgt.dashboard.figures import (
    build_error_history_figure,
    build_line_flow_figure,
    build_power_figure,
    build_residual_figure,
    build_trust_figure,
    build_voltage_figure,
)


def test_dashboard_starts_healthy_with_no_false_alarms() -> None:
    ctrl = DashboardController()
    for _ in range(10):
        snap = ctrl.step()
        assert snap.stage == LifecycleStage.NORMAL
        assert np.min(snap.bus_trust) == 1.0
        assert np.min(snap.line_trust) == 1.0
        assert snap.twin_rmse < 0.01


def test_autonomous_attack_detection_and_recovery_workflow() -> None:
    for kind in ["voltage_fdi", "power_fdi", "dos", "replay", "command"]:
        ctrl = DashboardController()
        ctrl.trigger_attack(kind)

        observed_stages: list[LifecycleStage] = []
        progress_values: list[int] = []
        min_twin_rmse_during_attack = 0.0

        for _ in range(25):
            snap = ctrl.step()
            observed_stages.append(snap.stage)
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


def test_dashboard_figures_and_callback_render() -> None:
    ctrl = DashboardController()
    snap = ctrl.step()

    figs = [
        build_voltage_figure(snap),
        build_power_figure(snap),
        build_line_flow_figure(snap),
        build_trust_figure(snap),
        build_residual_figure(snap),
        build_error_history_figure(snap),
    ]
    assert all(len(fig["data"]) >= 1 for fig in figs)
    assert all(fig["layout"]["paper_bgcolor"] == "#ffffff" for fig in figs)
    assert app.layout is not None

    callback_output = update_dashboard(1)
    assert len(callback_output) == 25


def test_wsgi_server_and_health_endpoint() -> None:
    client = server.test_client()
    health_resp = client.get("/healthz")
    assert health_resp.status_code == 200
    assert health_resp.data == b"ok"

    index_resp = client.get("/")
    assert index_resp.status_code == 200

    css_resp = client.get("/assets/styles.css")
    assert css_resp.status_code == 200
    assert b"attack-pill" in css_resp.data

    deps = client.get("/_dash-dependencies").get_json()
    cb = deps[0]
    for btn_id in ["btn-fdi", "btn-p-fdi", "btn-dos", "btn-replay", "btn-cmd"]:
        click_resp = client.post(
            "/_dash-update-component",
            json={
                "output": cb["output"],
                "outputs": [
                    {"id": o.split(".")[0], "property": o.split(".")[1]}
                    for o in cb["output"].strip(".").split("...")
                ],
                "inputs": [
                    {"id": "interval-component", "property": "n_intervals", "value": 1},
                    {"id": "btn-fdi", "property": "n_clicks", "value": 1 if btn_id == "btn-fdi" else 0},
                    {"id": "btn-p-fdi", "property": "n_clicks", "value": 1 if btn_id == "btn-p-fdi" else 0},
                    {"id": "btn-dos", "property": "n_clicks", "value": 1 if btn_id == "btn-dos" else 0},
                    {"id": "btn-replay", "property": "n_clicks", "value": 1 if btn_id == "btn-replay" else 0},
                    {"id": "btn-cmd", "property": "n_clicks", "value": 1 if btn_id == "btn-cmd" else 0},
                ],
                "changedPropIds": [f"{btn_id}.n_clicks"],
            },
        )
        assert click_resp.status_code == 200
        click_data = click_resp.get_json()["response"]
        assert click_data["kpi-trust-badge"]["children"] == "Isolating"
