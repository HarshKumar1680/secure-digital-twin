"""
Meeting 1 Demonstration Script
Shows the Grid state -> Sensor Noise -> Attack Injection
"""
from sgt.grid.sim import GridSim
from sgt.sensors.models import SensorNetwork
from sgt.attacks.simulator import AttackSimulator
from sgt.attacks.models import FDIAttack

def main():
    # ANSI Color Codes for terminal enhancement
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

    print(f"{CYAN}{BOLD}========================================================================{RESET}")
    print(f"{CYAN}{BOLD} TRUST-AWARE SECURE DIGITAL TWIN FOR CYBER-PHYSICAL POWER SYSTEMS{RESET}")
    print(f"{CYAN}{BOLD} PHASE 1: PHYSICAL SIMULATION & THREAT MODEL PROOF OF CONCEPT{RESET}")
    print(f"{CYAN}{BOLD}========================================================================\n{RESET}")

    # 1. Physical Grid Simulation
    print(f"{YELLOW}[STEP 1] INITIALIZING PHYSICAL GRID TOPOLOGY (IEEE-14){RESET}")
    grid = GridSim("case14")
    grid.step(load_multiplier=1.0)
    true_state = grid.get_state()
    print(" ↳ Physics Engine online. Calculating non-linear power flows...")
    print(f" ↳ {GREEN}True Physical Voltage at Substation 2: {true_state['bus_vm_pu'][2]:.4f} pu{RESET}\n")

    # 2. Sensor Network
    print(f"{YELLOW}[STEP 2] POLLING TELEMETRY (SENSOR NETWORK){RESET}")
    sensors = SensorNetwork()
    noisy_state = sensors.read_measurements(true_state)
    print(" ↳ Reading physical state... Applying Gaussian hardware noise...")
    print(f" ↳ {GREEN}Raw RTU Telemetry at Substation 2: {noisy_state['bus_vm_pu'][2]:.4f} pu{RESET}\n")

    # 3. Cyber-Attack
    print(f"{YELLOW}[STEP 3] INJECTING CYBER-ATTACK (FALSE DATA INJECTION){RESET}")
    print(" ↳ Attacker intercepting SCADA/DNP3 communications for Substation 2...")
    attacks = [FDIAttack(start_time=0, duration=10, targets={"bus_vm_pu": [2]}, magnitude=2.0)]
    attacker = AttackSimulator(attacks)
    
    # Simulate time step 5 (attack is active)
    perceived_state, labels = attacker.apply_attacks(current_time=5, state=noisy_state)
    
    print(f" ↳ {RED}{BOLD}!!! CRITICAL ALERT: TELEMETRY CORRUPTED IN TRANSIT !!!{RESET}")
    print(f" ↳ {RED}{BOLD}Corrupted Voltage at Substation 2 (Received by Control Center): {perceived_state['bus_vm_pu'][2]:.4f} pu{RESET}\n")
    
    print(f"{CYAN}{BOLD}========================================================================{RESET}")
    print(f"{CYAN}{BOLD} PHASE 1 COMPLETE:{RESET} The foundational physics engine is operational, and")
    print(" the data acquisition layer has been successfully compromised.")
    print(f"{CYAN}{BOLD}========================================================================{RESET}")

if __name__ == "__main__":
    main()
