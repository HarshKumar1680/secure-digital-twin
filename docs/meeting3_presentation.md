# Trust-Aware Secure Digital Twin for Cyber-Physical Power Systems
**Phase 3: Cyber-Physical Resilience & Real-Time Dashboard**

---

## Slide 1: The Actuator - Digital Twin (Phase 7 & 8)
**What happens after the AI catches the hacker?** 
* We use a mathematical algorithm called **Weighted Least Squares (WLS)** State Estimation.
* Normally, WLS uses all sensor data to calculate the state of the grid.
* **Our Trust-Aware WLS:** Our Digital Twin reads the scores from the Trust Engine. 
* If a sensor's trust score drops below `0.3` (because the AI caught it lying), the Digital Twin completely **isolates and deletes** that sensor's data from the physical calculations.

---

## Slide 2: Cyber-Physical Resilience
**How does the grid survive if we delete the sensor data?**
* **Physics & Redundancy:** Even if the hacker completely blinds Bus 2, the Digital Twin looks at the electrical power flowing across the physical transmission lines from Bus 1 and Bus 3.
* Using Kirchhoff's laws and Ohm's law, the Digital Twin can mathematically *reverse-engineer* exactly what the voltage at Bus 2 must be, without ever needing a sensor reading!
* This proves the system is not just detecting attacks; it is physically surviving them.

---

## Slide 3: The Orchestrator (Phase 9)
**Putting it all together:**
We built a `SecureDigitalTwinOrchestrator` that runs an autonomous loop every single second:
1. Physical Grid steps forward.
2. Sensors read the grid.
3. Attacker corrupts the data.
4. AI detects the corruption.
5. Trust Engine slashes the score.
6. Digital Twin isolates the sensor and calculates the true state.

---

## Slide 4: Live Interactive Dashboard (Phase 10)
*(Switch to the web browser to show the live Dashboard. Click the FDI and DoS buttons and let the teacher watch the AI, Trust Engine, and Digital Twin work together in real-time!)*
