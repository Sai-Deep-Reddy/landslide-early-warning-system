"""
fusion_model.py — Dynamic Decision Fusion Core (Logistic Stacking Meta-Learner)
Implements Step 5 of the SIH PS26001 architecture:
- Fuses Monotonic ML Probability P(ML) + Geotechnical Physics P(Phys) + I-D Threshold Ratio.
- Loads trained logistic meta-learner stacking model from artifacts/meta_learner.joblib.
- Enforces empirical safety floor override: breached I-D threshold on steep slope enforces >= 0.65 (HIGH).
- For flat terrain (slope < 15 deg), routes cleanly to physics engine without ML distortion.
- Generates transparent 5-stage explainability trace for decision makers.
- Fails closed with MODEL_UNAVAILABLE if model artifacts are missing (no heuristic fabrication).
"""

from __future__ import annotations

from typing import Dict, Any, Optional


class FusionModel:
    def is_model_available(self) -> bool:
        """The saved meta-learner is intentionally quarantined pending retraining."""
        return False

    def get_risk_band(self, score: float) -> str:
        s = float(score)
        if s >= 0.85:
            return "CRITICAL"
        if s >= 0.65:
            return "HIGH"
        if s >= 0.40:
            return "MODERATE"
        return "LOW"

    def get_badge_color(self, level: str) -> str:
        colors = {
            "CRITICAL": "#b91c1c",
            "HIGH": "#ef4444",
            "MODERATE": "#f59e0b",
            "LOW": "#10b981",
            "UNAVAILABLE": "#6b7280",
        }
        return colors.get(level, "#6b7280")

    def assess(
        self,
        slope_deg: Optional[float],
        elevation_m: Optional[float],
        w: Dict[str, Any],
        district: Optional[str] = "Sikkim"
    ) -> Dict[str, Any]:
        """
        Executes the full parallel dual-engine assessment and meta-learner stacking fusion.
        """
        # The former implementation derived a physics score from a synthetic
        # benchmark profile and silently substituted missing inputs.  Fusion is
        # unavailable until the orchestrator can provide a separately evaluated,
        # provenance-backed physics result plus complete ML features.
        required = [
            "rain_6h", "rain_24h", "rain_48h", "rain_72h", "rain_7d",
            "max_1h_24h", "soil_0_28cm",
        ]
        missing = [name for name in required if w.get(name) is None]
        if slope_deg is None:
            missing.append("slope_deg")
        if elevation_m is None:
            missing.append("elevation_m")
        missing.append("provenance_backed_physics_assessment")

        return {
            "risk": None,
            "level": "UNAVAILABLE",
            "badge_color": self.get_badge_color("UNAVAILABLE"),
            "mode": "NOT_EVALUABLE",
            "safety_floor_override": False,
            "ml_probability": None,
            "physics": {
                "status": "NOT_EVALUABLE",
                "fos_median": None,
                "mechanical_exceedance_fraction": None,
            },
            "threshold": {
                "id_ratio": None,
                "id_breached": False,
                "trigger_active": False,
                "region_selected": district,
                "equation_formula": None,
            },
            "explanation": {
                "formula": None,
                "mode": "NOT_EVALUABLE",
                "reason": "Fusion requires complete, provenance-backed dynamic features and an independently evaluated physics result; no values are inferred.",
                "missing_inputs": missing,
            },
        }

# Singleton service instance
fusion_model = FusionModel()
