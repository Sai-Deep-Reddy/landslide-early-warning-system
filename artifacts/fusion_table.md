| System / Model | Test ROC-AUC (95% CI) | PR-AUC (95% CI) | Precision | Recall | Brier Score |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **I-D threshold rule (published, ratio >= 1.0)** | 0.72 (0.535-0.882) | 0.523 (0.247-0.785) | 32.3% | 90.9% | 0.547 |
| **Physics FoS alone** | 0.539 (0.328-0.759) | 0.329 (0.175-0.626) | 25.0% | 100.0% | 0.33 |
| **Monotonic XGBoost alone** | 0.696 (0.512-0.868) | 0.492 (0.242-0.769) | 34.8% | 72.7% | 0.196 |
| **Fixed blend (0.55*ML + 0.45*Physics)** | 0.645 (0.441-0.846) | 0.445 (0.218-0.735) | 28.1% | 81.8% | 0.22 |
| **Learned Meta-Learner (L2 Logistic Stacking)** | 0.697 (0.539-0.857) | 0.4 (0.226-0.712) | 31.2% | 45.5% | 0.196 |
