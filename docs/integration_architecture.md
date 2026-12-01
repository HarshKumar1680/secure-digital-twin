# Integration Architecture

The Secure Digital Twin relies on a closed-loop sequence orchestrated by `SecureDigitalTwinOrchestrator`. 
This guarantees that physics, sensors, cyber attacks, AI models, and the trust-aware recovery mechanisms interact predictably at every timestep $t$.

## Pipeline Diagram

```mermaid
flowchart TD
    subgraph Physical Grid Layer
        A[GridSim] -->|True Physics State: dict| B(SensorNetwork)
    end
    
    subgraph Cyber/Attack Layer
        B -->|Noisy Sensor Readings: dict| C(AttackSimulator)
        C -->|Attacked State & True Labels: dict| D
    end

    subgraph Security AI Layer
        D[FeatureExtractor] -->|X matrix: ndarray| E(AI Detection Ensemble)
        E -->|Attack Probabilities: ndarray| F(TrustEngine)
    end
    
    subgraph Trust & Recovery Layer
        F -->|Sensor Trust Scores & Status| G(Digital Twin Estimator)
        D -.->|WLS Residuals| F
        C -->|Attacked State| G
        G -->|Filtered & Reconstructed State| H[Decision/Control Layer]
    end
```

## Component Interfaces

1. **GridSim**: Receives stochastic load multiplier vector, computes Newton-Raphson load flow, outputs `true_state`.
2. **SensorNetwork**: Ingests `true_state`, adds calibrated Gaussian noise per sensor type, outputs `noisy_state`.
3. **AttackSimulator**: Checks scheduled active attacks, mutates `noisy_state`, returns `attacked_state` and binary `labels`.
4. **FeatureExtractor**: Caches $t-1$ state, computes temporal Rate-of-Change, aggregates topological neighbors, outputs $(N_{sensors}, N_{features})$ matrix.
5. **DetectionModel**: Analyzes feature matrix, returns binary or probabilistic predictions array.
6. **TrustEngine**: Computes dynamic score using predictions and physical residuals, categorizes sensors, returns trust scalars.
7. **Digital Twin**: Runs WLS state estimation. Uses trust array to drop out malicious sensors (handled fully in Phase 8). Output is the finalized grid state.
