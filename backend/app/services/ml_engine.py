"""
ml_engine.py — Monotonic Machine Learning Inference Service
Implements Step 4 of the SIH PS26001 architecture:
- Loads the monotonic XGBoost classifier trained on genuine cited NER landslide events.
- Strictly bounds inference to valid training domain (slope >= 15 deg).
- For flat terrain (slope < 15 deg), returns None to allow clean physics routing.
- Guaranteed physical monotonicity: higher rainfall or steeper slope never reduces predicted probability.
"""

from __future__ import annotations

import os
import joblib
import numpy as np
from typing import Dict, Any, Optional

# Project root is 4 levels up from backend/app/services/ml_engine.py
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ARTIFACTS_DIR = os.path.join(PROJECT_ROOT, "artifacts")
DEFAULT_MODEL_PATH = os.path.join(ARTIFACTS_DIR, "xgb_monotone.joblib")

ML_FEATURES = [
    "rain_6h",
    "rain_24h",
    "rain_48h",
    "rain_72h",
    "rain_7d",
    "max_1h_24h",
    "soil_0_28cm",
    "slope_deg",
    "elevation_m"
]

ML_MIN_SLOPE = 15.0  # Training threshold: slopes below 15 deg are flat valley floors / alluvial plains


class MLEngine:
    def __init__(self, model_path: str = DEFAULT_MODEL_PATH):
        self.model_path = model_path
        self._model = None
        self._loaded = False

    def _ensure_loaded(self):
        if not self._loaded:
            if os.path.exists(self.model_path):
                self._model = joblib.load(self.model_path)
                self._loaded = True
            else:
                self._loaded = False

    def predict_probability(
        self,
        w: Dict[str, Any],
        slope_deg: Optional[float],
        elevation_m: Optional[float]
    ) -> Optional[float]:
        """
        Predicts landslide failure probability from dynamic weather telemetry and terrain.
        Returns None if slope < 15.0 deg or outside terrain coverage (physics route fallback).
        """
        # The bundled artifact was trained on incomplete regional coverage and is
        # coupled to an invalid fusion model.  Do not deserialize or expose it as a
        # calibrated probability.  A future validated model will replace this gate.
        return None


# Singleton service instance
ml_engine = MLEngine()
