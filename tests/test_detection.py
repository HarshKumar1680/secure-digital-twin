import numpy as np
import pandapower.networks as pn
import pytest

from sgt.detection.baseline import train_baseline_detector
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import IsoForestDetector


def test_feature_extraction() -> None:
    net = pn.case14()
    extractor = FeatureExtractor(net)
    assert 6 in extractor.neighbors[7]
    assert 7 in extractor.neighbors[6]

    state = {
        "bus_vm_pu": np.ones(14),
        "bus_va_degree": np.zeros(14),
        "bus_p_mw": np.zeros(14),
        "bus_q_mvar": np.zeros(14),
        "frequency_hz": np.full(14, 60.0),
    }
    residuals = {"bus_vm_pu": np.zeros(14)}

    X = extractor.extract(state, residuals)
    assert X.shape == (14, 8)

    # Second extraction to test rate of change and NaN resilience
    state["bus_vm_pu"] = np.ones(14) * 1.05
    state["bus_vm_pu"][4] = np.nan
    X2 = extractor.extract(state, residuals)
    assert not np.isnan(X2).any()
    assert X2[0, 5] == pytest.approx(0.05)


def test_isoforest_detector_interface() -> None:
    rng = np.random.default_rng(42)
    X_train = rng.normal(0.0, 0.1, size=(100, 8))
    X_test = rng.normal(0.0, 0.1, size=(20, 8))

    iso = IsoForestDetector()
    iso.fit(X_train)
    preds_iso = iso.predict(X_test)
    assert preds_iso.shape == (20,)
    assert set(np.unique(preds_iso)).issubset({0, 1})


def test_train_baseline_detector() -> None:
    detector = train_baseline_detector("case14", steps=10, seed=42)
    assert isinstance(detector, IsoForestDetector)
