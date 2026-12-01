"""
Sensitivity analysis for the Trust Engine.
"""
import numpy as np
import pandas as pd

from sgt.trust.engine import TrustEngine


def run_scenario(decay: float, recovery: float, attack_duration: int) -> dict[str, list[float]]:
    engine = TrustEngine(num_sensors=1, decay_rate=decay, recovery_rate=recovery)
    
    scores = []
    # 10 steps normal, attack_duration steps attack, 20 steps normal
    for t in range(10 + attack_duration + 20):
        if 10 <= t < (10 + attack_duration):
            # Attack active
            ai_conf = np.array([0.9])
            res = np.array([0.8])
            temp = np.array([0.1])
            spat = np.array([0.1])
        else:
            # Normal
            ai_conf = np.array([0.0])
            res = np.array([0.05])
            temp = np.array([0.95])
            spat = np.array([0.95])
            
        score = engine.update(ai_conf, res, temp, spat)[0]
        scores.append(score)
        
    return scores

def main():
    print("Running Trust Engine Sensitivity Analysis...")
    
    scenarios = [
        {"decay": 0.2, "recovery": 0.05, "desc": "Conservative (Slow decay, slow recovery)"},
        {"decay": 0.5, "recovery": 0.05, "desc": "Aggressive Decay (Fast drop, slow recovery)"},
        {"decay": 0.2, "recovery": 0.20, "desc": "Fast Recovery (Forgiving)"},
    ]
    
    results = {}
    for s in scenarios:
        scores = run_scenario(s["decay"], s["recovery"], attack_duration=5)
        results[s["desc"]] = scores
        
    df = pd.DataFrame(results)
    
    print("\nTrust Score Trajectories over Time (Rows = Timesteps):")
    print(df.round(3).to_string())
    
    df.to_csv("experiments/trust_sensitivity_results.csv")
    print("\nResults saved to experiments/trust_sensitivity_results.csv")

if __name__ == "__main__":
    main()
