# Mathematical Formalization of the Trust Model

## Overview
The trust engine operates as a dynamic, stateful filter that continuously evaluates the reliability of incoming sensor data. Rather than a binary "trusted vs. compromised" classification, each sensor is assigned a continuous score $T_i(t) \in [0, 1]$.

## Instantaneous Suspicion Score
At each timestep $t$, an instantaneous suspicion score $S_i(t)$ is computed for each sensor $i$. This score aggregates multiple independent verification domains:

$S_i(t) = w_1 P_{AI}(t) + w_2 R_{phys}(t) + w_3 (1 - C_{temp}(t)) + w_4 (1 - C_{spat}(t))$

Where:
*   $P_{AI}(t) \in [0, 1]$ is the anomaly output from the AI Detection model (`IsoForestDetector`).
*   $R_{phys}(t) \in [0, 1]$ is the normalized physical residual from the WLS state estimator.
*   $C_{temp}(t) \in [0, 1]$ represents temporal consistency (similarity to the previous timestep).
*   $C_{spat}(t) \in [0, 1]$ represents spatial agreement with topologically neighboring sensors.
*   $w_j$ are configurable weights (e.g., $w_1=0.4, w_2=0.3, w_3=0.15, w_4=0.15$) summing to 1.0.

## Dynamic Trust Update Rules
The trust score is updated iteratively. To prevent rapid oscillation ("flip-flopping") and to penalize sustained attacks aggressively, asymmetric rates are applied for decay ($\lambda_{decay}$) and recovery ($\lambda_{recovery}$), where $\lambda_{decay} > \lambda_{recovery}$.

If an anomaly is detected ($S_i(t) > 0.5$):
$T_i(t) = \max(0, T_i(t-1) - \lambda_{decay} \cdot S_i(t))$

If the system operates normally ($S_i(t) \le 0.5$):
$T_i(t) = \min(1, T_i(t-1) + \lambda_{recovery} \cdot (1 - S_i(t)))$

## Operational Thresholds
The continuous score dictates the sensor's role in the recovery layer:
*   **Trusted** ($T_i(t) \ge \tau_{down}$): The sensor data is used with full weight in state estimation.
*   **Down-weighted** ($\tau_{iso} \le T_i(t) < \tau_{down}$): The sensor's measurement variance is artificially inflated, reducing its impact on the WLS estimation.
*   **Isolated** ($T_i(t) < \tau_{iso}$): The sensor is mathematically removed from the observation matrix $H$, and its expected value is fully reconstructed from the digital twin.

## Ablation Study Plan
To validate the model, an ablation study will be conducted comparing system resilience under different configurations:
1. **Full Trust Model**: All components ($w_1, w_2, w_3, w_4$) active.
2. **AI-Only**: $w_1=1.0$, others $0.0$.
3. **Physics-Only**: $w_2=1.0$, others $0.0$.
4. **No Trust Decay**: Scores immediately reset (memoryless).
