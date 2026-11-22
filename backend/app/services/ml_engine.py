"""Quarantined ML inference interface.

No bundled artifact is validated for inference. Both direct loading and prediction
remain disabled until provenance-complete training, leakage-resistant evaluation
and calibration evidence are reviewed. Missing outputs are None, never zero risk.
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
        # Even direct calls must not deserialize quarantined artifacts.
        self._model = None
        self._loaded = False

    def predict_probability(
        self,
        w: Dict[str, Any],
        slope_deg: Optional[float],
        elevation_m: Optional[float]
    ) -> Optional[float]:
        """Return no probability while scientific validation is incomplete."""
        # The bundled artifact was trained on incomplete regional coverage and is
        # coupled to an invalid fusion model.  Do not deserialize or expose it as a
        # calibrated probability.  A future validated model will replace this gate.
        return None


# Singleton service instance
ml_engine = MLEngine()
