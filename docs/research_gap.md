# Research Gap Statement

Current digital twin implementations for power systems excel at high-fidelity physical modeling and real-time synchronization. Similarly, extensive literature exists on applying machine learning to detect anomalies and False Data Injection (FDI) attacks in power grid sensor networks. 

However, a critical research gap remains in the **post-detection operational resilience**. Most security frameworks stop at flagging an anomaly or generating an alert. They lack an automated mechanism to dynamically evaluate the ongoing reliability of individual sensors and to gracefully degrade or recover the system's observability.

This project addresses this gap by introducing a **Trust-Aware Secure Digital Twin**. It not only detects malicious data using physics-informed AI anomaly detection (`IsoForestDetector`) but translates these detections into a continuous, dynamic **trust score** for every sensor. By programmatically isolating low-trust sensors and reconstructing missing data through trusted neighbors and the underlying physical model, this framework ensures that the digital twin can maintain an accurate, reliable state estimation and continue operating safely even while under sustained cyber-physical attack.
