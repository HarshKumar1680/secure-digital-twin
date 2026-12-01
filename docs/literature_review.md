# Literature Review

## Digital Twins for Power Systems
Digital twins in power systems are utilized to create a high-fidelity virtual replica of the physical grid. These models enable real-time monitoring, predictive maintenance, and operational optimization. Traditional digital twins primarily focus on physical modeling and data synchronization but often lack integrated cyber-security layers. State estimation forms the core of these models, mapping raw sensor data to the physical state of the grid.

## False Data Injection (FDI) Against State Estimation
False Data Injection (FDI) attacks aim to manipulate sensor readings such that the errors bypass traditional bad data detection (BDD) algorithms. By exploiting knowledge of the grid topology and admittance matrix, attackers can inject stealthy vectors that alter the estimated system state without triggering alarms. Extensive research has demonstrated that conventional Weighted Least Squares (WLS) state estimation is highly vulnerable to such mathematically formulated attacks.

## PMU Security
Phasor Measurement Units (PMUs) provide high-resolution, synchronized measurements critical for modern grid observability. However, PMU networks rely on GPS timing and IP-based communication networks, making them susceptible to spoofing, delay, and denial-of-service (DoS) attacks. While encryption and authentication mechanisms exist, they do not inherently validate the physical correctness of the transmitted data.

## Trust and Reputation Models for Sensors
Trust and reputation models have been proposed in Internet of Things (IoT) and vehicular networks to isolate compromised nodes. In these models, a trust score is dynamically updated based on historical behavior, peer agreement, and temporal consistency. The application of dynamic trust scoring specifically tailored to power system sensors—integrating physics-based residuals and AI-based anomaly detection—remains largely unexplored in existing literature.

## Resilient State Estimation
Robust state estimation techniques, such as Least Absolute Value (LAV) estimation, have been developed to mitigate the impact of outliers. While these methods improve resilience against random noise and gross errors, they struggle against coordinated FDI attacks. Machine learning approaches, including Autoencoders and Generative Adversarial Networks (GANs), are increasingly used to detect anomalies, but a comprehensive framework that connects detection, dynamic sensor isolation, and continuous state reconstruction is required.
