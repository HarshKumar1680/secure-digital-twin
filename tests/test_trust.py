import numpy as np
import pytest

from sgt.trust.engine import TrustEngine


def test_trust_decay() -> None:
    engine = TrustEngine(num_sensors=1, decay_rate=0.2, recovery_rate=0.05)
    
    # Initial state should be 1.0
    assert engine.scores[0] == 1.0
    
    # Simulate a highly suspicious event (AI confidence = 1.0, high residuals)
    ai_conf = np.array([1.0])
    res = np.array([1.0])
    temp = np.array([0.0]) # low consistency
    spat = np.array([0.0]) # low agreement
    
    engine.update(ai_conf, res, temp, spat)
    
    # Trust should drop by approx decay_rate * suspicion (suspicion=1.0)
    assert engine.scores[0] == pytest.approx(0.8)
    
    # State should be down-weighted or trusted depending on threshold (default 0.7/0.3)
    states = engine.get_sensor_states()
    assert states[0] == 2 # 0.8 >= 0.7 (Trusted)
    
    # Hit it again
    engine.update(ai_conf, res, temp, spat)
    assert engine.scores[0] == pytest.approx(0.6)
    
    states = engine.get_sensor_states()
    assert states[0] == 1 # 0.6 is between 0.3 and 0.7 (Down-weighted)

def test_trust_recovery() -> None:
    engine = TrustEngine(num_sensors=1, decay_rate=0.5, recovery_rate=0.1)
    engine.scores[0] = 0.1 # start almost isolated
    
    # Simulate normal conditions
    ai_conf = np.array([0.0])
    res = np.array([0.0])
    temp = np.array([1.0])
    spat = np.array([1.0])
    
    engine.update(ai_conf, res, temp, spat)
    
    # Suspicion is 0.0. Gain is recovery_rate * (1 - 0) = 0.1
    assert engine.scores[0] == pytest.approx(0.2)
    
    # Ensure it bounds at 1.0
    for _ in range(20):
        engine.update(ai_conf, res, temp, spat)
        
    assert engine.scores[0] == 1.0

def test_trust_bounds() -> None:
    engine = TrustEngine(num_sensors=1, decay_rate=0.5, recovery_rate=0.5)
    
    # Try to drive below 0
    engine.update(np.array([1.0]), np.array([1.0]), np.array([0.0]), np.array([0.0]))
    engine.update(np.array([1.0]), np.array([1.0]), np.array([0.0]), np.array([0.0]))
    engine.update(np.array([1.0]), np.array([1.0]), np.array([0.0]), np.array([0.0]))
    assert engine.scores[0] == 0.0
    
    states = engine.get_sensor_states()
    assert states[0] == 0 # Isolated
