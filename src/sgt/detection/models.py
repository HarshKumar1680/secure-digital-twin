import pickle

import numpy as np
import torch
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from torch import nn
from xgboost import XGBClassifier


class DetectionModel:
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        raise NotImplementedError
    def predict(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError
    def save(self, path: str) -> None:
        with open(path, 'wb') as f:
            pickle.dump(self, f)
    @classmethod
    def load(cls, path: str) -> "DetectionModel":
        with open(path, 'rb') as f:
            return pickle.load(f)  # type: ignore

class RFDetector(DetectionModel):
    def __init__(self) -> None:
        self.model = RandomForestClassifier(n_estimators=50, random_state=42)
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        if y is not None:
            self.model.fit(X, y)
    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)  # type: ignore

class XGBDetector(DetectionModel):
    def __init__(self) -> None:
        self.model = XGBClassifier(n_estimators=50, random_state=42, use_label_encoder=False, eval_metric='logloss')
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        if y is not None:
            self.model.fit(X, y)
    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)  # type: ignore

class IsoForestDetector(DetectionModel):
    def __init__(self) -> None:
        self.model = IsolationForest(contamination=0.1, random_state=42)
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        # Unsupervised, fits only on X (preferably normal data, but works generally)
        self.model.fit(X)
    def predict(self, X: np.ndarray) -> np.ndarray:
        preds = self.model.predict(X)
        # IsolationForest: 1 is inlier, -1 is outlier. Map to 0=normal, 1=attack.
        return (preds == -1).astype(int)  # type: ignore

class AutoencoderNN(nn.Module):
    def __init__(self, input_dim: int) -> None:
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(input_dim, 4), nn.ReLU())
        self.decoder = nn.Sequential(nn.Linear(4, input_dim))
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x))  # type: ignore

class AutoencoderDetector(DetectionModel):
    def __init__(self, input_dim: int = 8, threshold: float = 0.05) -> None:
        self.model = AutoencoderNN(input_dim)
        self.threshold = threshold
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        optimizer = torch.optim.Adam(self.model.parameters(), lr=0.01)
        criterion = nn.MSELoss()
        X_t = torch.FloatTensor(X)
        for _ in range(50):
            optimizer.zero_grad()
            out = self.model(X_t)
            loss = criterion(out, X_t)
            loss.backward()
            optimizer.step()
    def predict(self, X: np.ndarray) -> np.ndarray:
        self.model.eval()
        with torch.no_grad():
            X_t = torch.FloatTensor(X)
            out = self.model(X_t)
            mse = torch.mean((out - X_t)**2, dim=1).numpy()
            return (mse > self.threshold).astype(int)  # type: ignore

class LSTMNN(nn.Module):
    def __init__(self, input_dim: int) -> None:
        super().__init__()
        self.lstm = nn.LSTM(input_size=input_dim, hidden_size=8, batch_first=True)
        self.fc = nn.Linear(8, 1)
        self.sigmoid = nn.Sigmoid()
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x shape: (batch, seq_len=1, features)
        out, _ = self.lstm(x)
        return self.sigmoid(self.fc(out[:, -1, :]))

class LSTMDetector(DetectionModel):
    def __init__(self, input_dim: int = 8) -> None:
        self.model = LSTMNN(input_dim)
    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> None:
        if y is None:
            return
        optimizer = torch.optim.Adam(self.model.parameters(), lr=0.01)
        criterion = nn.BCELoss()
        # Reshape to (N, 1, features)
        X_t = torch.FloatTensor(X).unsqueeze(1)
        y_t = torch.FloatTensor(y).unsqueeze(1)
        for _ in range(50):
            optimizer.zero_grad()
            out = self.model(X_t)
            loss = criterion(out, y_t)
            loss.backward()
            optimizer.step()
    def predict(self, X: np.ndarray) -> np.ndarray:
        self.model.eval()
        with torch.no_grad():
            X_t = torch.FloatTensor(X).unsqueeze(1)
            out = self.model(X_t).numpy().squeeze()
            # If shape is 0-d
            if out.ndim == 0:
                out = np.expand_dims(out, 0)
            return (out > 0.5).astype(int)  # type: ignore
