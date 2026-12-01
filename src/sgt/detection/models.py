import pickle

import numpy as np
from sklearn.ensemble import IsolationForest


class DetectionModel:
    """Base interface for anomaly detection models."""

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        raise NotImplementedError

    def predict(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def save(self, path: str) -> None:
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: str) -> "DetectionModel":
        with open(path, "rb") as f:
            loaded: DetectionModel = pickle.load(f)
            return loaded


class IsoForestDetector(DetectionModel):
    """Unsupervised Isolation Forest detector for spatio-temporal sensor features."""

    def __init__(self, contamination: float | str = 0.01, random_state: int = 42) -> None:
        self.model = IsolationForest(
            contamination=contamination,
            random_state=random_state,
        )

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        self.model.fit(X)

    def predict(self, X: np.ndarray) -> np.ndarray:
        preds: np.ndarray = self.model.predict(X)
        # IsolationForest maps 1 -> inlier (normal = 0), -1 -> outlier (attack = 1).
        result: np.ndarray = (preds == -1).astype(int)
        return result
