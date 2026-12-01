import json
import os

import pandas as pd

from sgt.attacks.models import DoSAttack, FDIAttack, ReplayAttack
from sgt.evaluation.benchmark import BenchmarkRunner


def main() -> None:
    os.makedirs("experiments/results", exist_ok=True)
    
    print("--- Starting Benchmarks ---")
    
    # Define an attack scenario
    # Multiple attacks spaced out to test recovery and re-attack
    attacks = [
        FDIAttack(start_time=10, duration=10, targets={"bus_vm_pu": [2, 3]}, magnitude=2.0),
        DoSAttack(start_time=30, duration=5, targets={"bus_vm_pu": [4, 5]}),
        ReplayAttack(start_time=45, duration=10, targets={"bus_p_mw": [10, 11]})
    ]
    
    # Run Baseline (No Trust)
    print("Running Baseline (No Trust)...")
    runner_baseline = BenchmarkRunner(steps=70, use_trust=False)
    df_baseline = runner_baseline.run(attacks)
    
    # Run Proposed (With Trust)
    print("Running Proposed (With Trust)...")
    runner_trust = BenchmarkRunner(steps=70, use_trust=True)
    df_trust = runner_trust.run(attacks)
    
    # Combine results
    df_combined = pd.concat([df_baseline, df_trust], ignore_index=True)
    df_combined.to_csv("experiments/results/benchmark_data.csv", index=False)
    
    # Calculate Summary Metrics
    # We care about RMSE during attack periods
    attack_mask_baseline = df_baseline["attack_active"] == True
    rmse_baseline_attack = df_baseline.loc[attack_mask_baseline, "rmse"].mean()
    
    attack_mask_trust = df_trust["attack_active"] == True
    rmse_trust_attack = df_trust.loc[attack_mask_trust, "rmse"].mean()
    
    metrics = {
        "rmse_during_attack_baseline": float(rmse_baseline_attack),
        "rmse_during_attack_proposed": float(rmse_trust_attack),
        "improvement_percent": float((rmse_baseline_attack - rmse_trust_attack) / rmse_baseline_attack * 100)
    }
    
    print("\n--- Benchmark Results ---")
    print(f"RMSE Baseline (Attack Active): {metrics['rmse_during_attack_baseline']:.4f}")
    print(f"RMSE Proposed (Attack Active): {metrics['rmse_during_attack_proposed']:.4f}")
    print(f"Improvement: {metrics['improvement_percent']:.2f}%")
    
    with open("experiments/results/benchmark_metrics.json", "w") as f:
        json.dump(metrics, f, indent=4)
        
    print("\nResults saved to experiments/results/")

if __name__ == "__main__":
    main()
