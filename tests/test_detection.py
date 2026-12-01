import numpy as np
import pandapower.networks as pn
import pytest

from sgt.detection.features import FeatureExtractor
from sgt.detection.models import (
    IsoForestDetector,
    RFDetector,
)


def test_feature_extraction() -> None:
    net = pn.case14()
    extractor = FeatureExtractor(net)
    
    state = {
        "bus_vm_pu": np.ones(14),
        "bus_va_degree": np.zeros(14),
        "bus_p_mw": np.zeros(14),
        "bus_q_mvar": np.zeros(14),
        "frequency_hz": np.full(14, 60.0)
    }
    residuals = {"bus_vm_pu": np.zeros(14)}
    
    X = extractor.extract(state, residuals)
    assert X.shape == (14, 8)
    
    # Second extraction to test rate of change
    state["bus_vm_pu"] = np.ones(14) * 1.05
    X2 = extractor.extract(state, residuals)
    assert X2[0, 5] == pytest.approx(0.05)  # roc_vm feature

def test_model_interfaces() -> None:
    X_train = np.random.rand(100, 8)
    y_train = np.random.randint(0, 2, 100)
    
    X_test = np.random.rand(20, 8)
    
    # Test a supervised model
    rf = RFDetector()
    rf.fit(X_train, y_train)
    preds = rf.predict(X_test)
    assert preds.shape == (20,)
    assert set(np.unique(preds)).issubset({0, 1})
    
    # Test an unsupervised model
    iso = IsoForestDetector()
    iso.fit(X_train)
    preds_iso = iso.predict(X_test)
    assert preds_iso.shape == (20,)
    assert set(np.unique(preds_iso)).issubset({0, 1})
