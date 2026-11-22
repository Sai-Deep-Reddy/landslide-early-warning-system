"""Quarantined legacy fusion adapter. Never loads model artifacts."""
from app.services.risk_engine import ResearchAssessmentUnavailable

class FusionModel:
    def __init__(self, artifacts_dir=None, bands=None):
        self.ml = None
        self.meta = None

    def assess(self, *args, **kwargs):
        raise ResearchAssessmentUnavailable("Fusion unavailable until independently validated physics and ML, calibration and out-of-fold training exist.")

    def band(self, risk):
        raise ResearchAssessmentUnavailable("Unvalidated risk scores cannot be assigned warning bands.")
