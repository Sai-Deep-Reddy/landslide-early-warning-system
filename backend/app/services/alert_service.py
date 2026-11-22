"""Retired legacy alert interface. Never fabricates reports or risk warnings.

Use the persistent /api/v1/feedback submission workflow for unverified reports.
Listing/review requires authenticated access and remains locked.
"""
from app.services.cap_alert import OperationalWarningDisabled


class AlertService:
    def get_active_alerts(self, rain_boost_pct=0.0):
        raise OperationalWarningDisabled("Operational alerts unavailable, not an all-clear. Use research status APIs.")

    def add_field_report(self, *args, **kwargs):
        raise OperationalWarningDisabled("Legacy report submission retired; use /api/v1/feedback.")

    def get_field_reports(self):
        raise OperationalWarningDisabled("Report listing requires authenticated access.")


alert_service = AlertService()
