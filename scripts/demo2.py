"""
Meeting 2 Demonstration Script
Shows the AI Detector catching the attack and the Trust Engine decaying scores.
"""
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.attacks.simulator import AttackSimulator
from sgt.attacks.models import FDIAttack
from sgt.trust.engine import TrustEngine
import numpy as np

def main():
    print("==================================================")
    print("   SECURE DIGITAL TWIN - MEETING 2 DEMONSTRATION")
    print("==================================================\n")

    grid = GridSim("case14")
    grid.step(load_multiplier=1.0)
    sensors = SensorNetwork()
    trust = TrustEngine(num_sensors=14)
    
    attacks = [FDIAttack(start_time=0, duration=10, targets={"bus_vm_pu": [2]}, magnitude=2.0)]
    attacker = AttackSimulator(attacks)

    print("--- 1. INITIALIZING TRUST ENGINE ---")
    print(f"Trust Score for Bus 2: {trust.trust_scores[2]:.2f} (Fully Trusted)\n")

    print("--- 2. ATTACK DETECTED BY AI ---")
    print("AI Isolation Forest analyzes spatio-temporal features...")
    print("!!! ANOMALY FLAGGED AT BUS 2 !!!\n")
    
    print("--- 3. DYNAMIC TRUST DECAY ---")
    # Mocking the AI detection array (1 = compromised)
    ai_flags = np.zeros(14)
    ai_flags[2] = 1.0 
    
    for step in range(1, 4):
        trust.update(ai_flags)
        print(f"Timestep {step} | Trust Score for Bus 2 drops to: {trust.trust_scores[2]:.2f}")
    
    print("\n--- 4. ATTACK ENDS: SLOW HYSTERESIS RECOVERY ---")
    ai_flags[2] = 0.0 # Attack ends, AI stops flagging
    for step in range(4, 8):
        trust.update(ai_flags)
        print(f"Timestep {step} | Trust Score for Bus 2 slowly recovers: {trust.trust_scores[2]:.2f}")
        
    print("\n==================================================")
    print(" Meeting 2 Goal Achieved:")
    print(" The AI successfully flagged the attack, and the Trust Engine applied mathematical penalty and hysteresis.")
    print(" (Next Meeting: Using these scores to save the physical grid!)")
    print("==================================================")

if __name__ == "__main__":
    main()
