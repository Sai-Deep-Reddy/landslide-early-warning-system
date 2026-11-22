"""Retired unvalidated risk engine; compatibility boundary only.

No imputed rainfall, soil moisture, arbitrary hazard floor or saved model is used.
The supported research workflows are exposed by app.api.v1.
"""

class ResearchAssessmentUnavailable(RuntimeError):
    pass

class RiskEngine:
    def calculate_risk(self, *args, **kwargs):
        raise ResearchAssessmentUnavailable("Risk assessment unavailable: verified observations, site inputs and model validation required.")

    def calculate_custom_risk(self, *args, **kwargs):
        raise ResearchAssessmentUnavailable("Manual inputs do not establish provenance or unlock risk inference.")

risk_engine = RiskEngine()
