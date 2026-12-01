"""
Generate dataset, train detection models, and evaluate.
"""
import os

import numpy as np
import pandas as pd

from sgt.attacks.models import DoSAttack, FDIAttack, ReplayAttack
from sgt.attacks.simulator import AttackSimulator
from sgt.detection.features import FeatureExtractor
from sgt.detection.models import (
    AutoencoderDetector,
    IsoForestDetector,
    LSTMDetector,
    RFDetector,
    XGBDetector,
)
from sgt.evaluation.metrics import Evaluator
from sgt.grid.profiles import LoadProfileGenerator
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.twin.core import DigitalTwin


def generate_dataset(num_steps: int = 100):
    sim = GridSim("case14")
    gen = LoadProfileGenerator(num_steps=num_steps, seed=42)
    profiles = gen.generate(num_loads=sim.get_num_loads())
    
    sensors = SensorNetwork(seed=42)
    twin = DigitalTwin(sim.net)
    feat_extractor = FeatureExtractor(sim.net)
    
    # Setup some attacks
    attacks = [
        FDIAttack(start_time=20, duration=10, targets={"bus_vm_pu": [2]}, magnitude=0.15),
        DoSAttack(start_time=50, duration=5, targets={"bus_vm_pu": [4]}),
        ReplayAttack(start_time=75, duration=10, targets={"bus_vm_pu": [5]})
    ]
    attack_sim = AttackSimulator(attacks)
    
    X_list = []
    y_list = []
    
    for t in range(num_steps):
        # 1. Physics step
        sim.step(profiles[t])
        true_state = sim.get_state()
        
        # 2. Add baseline sensor noise
        noisy_state = sensors.read_measurements(true_state)
        
        # 3. Apply Cyber Attacks
        attacked_state, labels = attack_sim.apply_attacks(t, noisy_state)
        
        # 4. Twin state estimation & residuals
        twin.update(attacked_state)
        residuals = twin.get_residuals(attacked_state)
        
        # 5. Extract Features
        X_t = feat_extractor.extract(attacked_state, residuals) # shape: (14, 8)
        
        # We'll focus only on voltage labels for simplicity (predicting if bus voltage is attacked)
        y_t = labels["bus_vm_pu"] # shape: (14,)
        
        # Because NaNs (DoS) break sklearn models, we fill them with -999.0
        X_t = np.nan_to_num(X_t, nan=-999.0)
        
        X_list.append(X_t)
        y_list.append(y_t)
        
    X = np.vstack(X_list) # shape (1400, 8)
    y = np.concatenate(y_list) # shape (1400,)
    
    return X, y

def main():
    print("Generating dataset...")
    X, y = generate_dataset(num_steps=200) # 14 buses * 200 steps = 2800 samples
    
    # Strict chronological split: first 60% train, next 40% test
    split_idx = int(len(X) * 0.6)
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    
    print(f"Train set: {X_train.shape}, Test set: {X_test.shape}")
    print(f"Attack ratio train: {y_train.mean():.3f}, test: {y_test.mean():.3f}")
    
    models = {
        "Random Forest": RFDetector(),
        "XGBoost": XGBDetector(),
        "Isolation Forest": IsoForestDetector(),
        "Autoencoder": AutoencoderDetector(input_dim=8),
        "LSTM": LSTMDetector(input_dim=8)
    }
    
    results = []
    
    if not os.path.exists("experiments/models"):
        os.makedirs("experiments/models")
        
    for name, model in models.items():
        print(f"Training {name}...")
        model.fit(X_train, y_train)
        
        # Save model artifact
        model_path = f"experiments/models/{name.replace(' ', '_').lower()}_model"
        if "Autoencoder" in name or "LSTM" in name:
            model_path += ".pt"
        else:
            model_path += ".pkl"
        model.save(model_path)
        
        print(f"Evaluating {name}...")
        y_pred = model.predict(X_test)
        
        metrics = Evaluator.evaluate(y_test, y_pred)
        # Assuming one logical timeline for delay calculation (simplification)
        metrics["Detection Delay"] = Evaluator.detection_delay(y_test, y_pred)
        
        metrics["Model"] = name
        results.append(metrics)
        
    df = pd.DataFrame(results).set_index("Model")
    print("\n--- Model Evaluation Results ---")
    print(df.to_string())
    
    df.to_csv("experiments/model_metrics.csv")
    print("\nSaved artifacts to experiments/models/ and metrics to experiments/model_metrics.csv")

if __name__ == "__main__":
    main()
