"""TerraSentinel Authentic Model Trainer Entry Point
Directly addresses Audit Finding [F5]:
Replaces synthetic dataset generation with authentic GSI landslide inventory and IMD gridded rainfall training.
Trains Monotonic XGBoost Classifier and Stacking Meta-Learner.
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from ml_pipeline.train_ml import run_training

if __name__ == "__main__":
    features_csv = BASE_DIR / "ml_pipeline" / "features.csv"
    artifacts_dir = BASE_DIR / "artifacts"
    run_training(features_csv=str(features_csv), out_dir=str(artifacts_dir))
