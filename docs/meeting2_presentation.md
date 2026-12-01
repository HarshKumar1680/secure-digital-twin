# Trust-Aware Secure Digital Twin for Cyber-Physical Power Systems
**Phase 2: AI Detection & The Dynamic Trust Engine**

---

## Slide 1: The AI Detection Engine (Phase 4 & 5)
**How do we catch a "perfect" hacker?** 
* Standard physical fault detectors (like Chi-Square tests) can be fooled by a smart hacker executing a "stealthy" FDI attack.
* **Our Solution:** We built an AI Detection Engine using an **Isolation Forest** (an unsupervised Machine Learning algorithm).
* It extracts **Spatio-Temporal Features**: 
  * It looks at a sensor's history (Temporal).
  * It compares a sensor to its physically connected neighbors (Spatial).
* **Result:** If a hacker spikes Bus 2, but Bus 1 and Bus 3 stay perfectly normal, the AI instantly flags it as an anomaly.

---

## Slide 2: The Dynamic Trust Engine (Phase 6)
**The Flaw in Traditional Security:**
* Most systems simply trigger a binary alarm ("ATTACK DETECTED!") and crash or shut down the grid. This is exactly what the hacker wants (Denial of Service).
* **Our Solution:** We built a mathematical **Trust Engine**.
* Every single sensor on the grid is assigned a Trust Score between 0.0 (Untrusted) and 1.0 (Fully Trusted).

---

## Slide 3: Decay and Hysteresis
**How the Trust Score moves:**
* **Rapid Penalty (Decay):** The moment the AI flags a sensor, the Trust Engine violently drops that sensor's score (e.g., -0.2 per second). 
* **Slow Recovery (Hysteresis):** When the hacker stops the attack, the trust score does *not* instantly jump back to 1.0. It recovers very slowly.
* **Why?** This mathematical hysteresis prevents an attacker from rapidly toggling their hack on and off to bypass our security system.

---

## Slide 4: Live Demonstration
*(Switch to VS Code to run the Meeting 2 script: Watch the AI flag an attack and the Trust Engine slash the scores in real-time!)*
