"""TerraSentinel Data Repositories
Data access object patterns for feedback reports, alerts, research assessments, and audit logs.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from app.db.database import db_manager


class FeedbackRepository:
    @staticmethod
    def create(
        reporter_name: str,
        location_name: str,
        latitude: float,
        longitude: float,
        observation_type: str,
        event_timestamp: str,
        contact_info: Optional[str] = None,
        description: Optional[str] = None,
        rainfall_condition: Optional[str] = None,
        evidence_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        report_id = f"rpt_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with db_manager.session() as conn:
            conn.execute(
                """
                INSERT INTO feedback_reports (
                    report_id, reporter_name, contact_info, location_name,
                    latitude, longitude, observation_type, event_timestamp,
                    description, rainfall_condition, evidence_url, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'RECEIVED', ?)
                """,
                (
                    report_id,
                    reporter_name,
                    contact_info,
                    location_name,
                    latitude,
                    longitude,
                    observation_type,
                    event_timestamp,
                    description,
                    rainfall_condition,
                    evidence_url,
                    now,
                ),
            )
        return FeedbackRepository.get_by_id(report_id)

    @staticmethod
    def get_by_id(report_id: str) -> Optional[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute("SELECT * FROM feedback_reports WHERE report_id = ?", (report_id,))
            row = cur.fetchone()
            if row:
                return dict(row)
            return None

    @staticmethod
    def list_all(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute(
                "SELECT * FROM feedback_reports ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def count() -> int:
        with db_manager.session() as conn:
            return conn.execute("SELECT COUNT(*) FROM feedback_reports").fetchone()[0]


class AlertRepository:
    @staticmethod
    def create(
        region_id: str,
        severity: str,
        trigger_source: str,
        summary: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        alert_id = f"alt_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        payload_str = json.dumps(payload or {})
        with db_manager.session() as conn:
            conn.execute(
                """
                INSERT INTO alerts (
                    alert_id, region_id, severity, trigger_source, status,
                    operational_warning_eligible, classification, summary, payload, created_at
                ) VALUES (?, ?, ?, ?, 'ACTIVE', 0, 'RESEARCH_ONLY', ?, ?, ?)
                """,
                (
                    alert_id,
                    region_id,
                    severity,
                    trigger_source,
                    summary,
                    payload_str,
                    now,
                ),
            )
        return AlertRepository.get_by_id(alert_id)

    @staticmethod
    def get_by_id(alert_id: str) -> Optional[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["operational_warning_eligible"] = bool(d["operational_warning_eligible"])
                try:
                    d["payload"] = json.loads(d["payload"]) if d["payload"] else {}
                except Exception:
                    pass
                return d
            return None

    @staticmethod
    def list_all(
        region_id: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM alerts WHERE 1=1"
        params = []
        if region_id:
            query += " AND region_id = ?"
            params.append(region_id)
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with db_manager.session() as conn:
            cur = conn.execute(query, tuple(params))
            results = []
            for r in cur.fetchall():
                d = dict(r)
                d["operational_warning_eligible"] = bool(d["operational_warning_eligible"])
                try:
                    d["payload"] = json.loads(d["payload"]) if d["payload"] else {}
                except Exception:
                    pass
                results.append(d)
            return results

    @staticmethod
    def count() -> int:
        with db_manager.session() as conn:
            return conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]


class ResearchAssessmentRepository:
    @staticmethod
    def create(
        location_name: str,
        latitude: float,
        longitude: float,
        slope_degrees: float,
        lithology_code: str,
        rainfall_duration_hours: float,
        rainfall_intensity_mm_h: float,
        factor_of_safety: float,
        failure_probability: float,
        calculation_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        assessment_id = f"asm_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        meta_str = json.dumps(calculation_metadata or {})
        with db_manager.session() as conn:
            conn.execute(
                """
                INSERT INTO research_assessments (
                    assessment_id, location_name, latitude, longitude,
                    slope_degrees, lithology_code, rainfall_duration_hours,
                    rainfall_intensity_mm_h, factor_of_safety, failure_probability,
                    research_only_flag, calculation_metadata, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    assessment_id,
                    location_name,
                    latitude,
                    longitude,
                    slope_degrees,
                    lithology_code,
                    rainfall_duration_hours,
                    rainfall_intensity_mm_h,
                    factor_of_safety,
                    failure_probability,
                    meta_str,
                    now,
                ),
            )
        return ResearchAssessmentRepository.get_by_id(assessment_id)

    @staticmethod
    def get_by_id(assessment_id: str) -> Optional[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute("SELECT * FROM research_assessments WHERE assessment_id = ?", (assessment_id,))
            row = cur.fetchone()
            if row:
                d = dict(row)
                d["research_only_flag"] = bool(d["research_only_flag"])
                try:
                    d["calculation_metadata"] = json.loads(d["calculation_metadata"]) if d["calculation_metadata"] else {}
                except Exception:
                    pass
                return d
            return None

    @staticmethod
    def list_all(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute(
                "SELECT * FROM research_assessments ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            items = []
            for r in cur.fetchall():
                d = dict(r)
                d["research_only_flag"] = bool(d["research_only_flag"])
                try:
                    d["calculation_metadata"] = json.loads(d["calculation_metadata"]) if d["calculation_metadata"] else {}
                except Exception:
                    pass
                items.append(d)
            return items


class IngestionRunRepository:
    @staticmethod
    def log_run(
        provider_name: str,
        status: str,
        records_processed: int = 0,
        source_resolution: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        run_id = f"ing_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        with db_manager.session() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_runs (
                    run_id, provider_name, status, records_processed,
                    source_resolution, notes, executed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    provider_name,
                    status,
                    records_processed,
                    source_resolution,
                    notes,
                    now,
                ),
            )
        return {
            "run_id": run_id,
            "provider_name": provider_name,
            "status": status,
            "records_processed": records_processed,
            "source_resolution": source_resolution,
            "executed_at": now,
        }

    @staticmethod
    def list_runs(limit: int = 20) -> List[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute("SELECT * FROM ingestion_runs ORDER BY executed_at DESC LIMIT ?", (limit,))
            return [dict(r) for r in cur.fetchall()]


class AuditRepository:
    @staticmethod
    def record(action: str, actor: str = "system", detail: Optional[str] = None):
        now = datetime.now(timezone.utc).isoformat()
        with db_manager.session() as conn:
            conn.execute(
                "INSERT INTO audit_logs (action, actor, detail, timestamp) VALUES (?, ?, ?, ?)",
                (action, actor, detail, now),
            )


class SubscriberRepository:
    @staticmethod
    def add(name: str, phone_number: str, channel: str = "SMS") -> Dict[str, Any]:
        sub_id = f"sub_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc).isoformat()
        with db_manager.session() as conn:
            conn.execute(
                """
                INSERT INTO subscribers (subscriber_id, name, phone_number, channel, status, created_at)
                VALUES (?, ?, ?, ?, 'ACTIVE', ?)
                ON CONFLICT(phone_number) DO UPDATE SET name = excluded.name, status = 'ACTIVE'
                """,
                (sub_id, name, phone_number, channel, now),
            )
        return {"subscriber_id": sub_id, "name": name, "phone_number": phone_number, "channel": channel, "status": "ACTIVE"}

    @staticmethod
    def list_all() -> List[Dict[str, Any]]:
        with db_manager.session() as conn:
            cur = conn.execute("SELECT subscriber_id, name, phone_number, channel, status, created_at FROM subscribers WHERE status = 'ACTIVE'")
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def remove(phone_number: str) -> bool:
        with db_manager.session() as conn:
            cur = conn.execute("DELETE FROM subscribers WHERE phone_number = ?", (phone_number,))
            return cur.rowcount > 0

    @staticmethod
    def count() -> int:
        with db_manager.session() as conn:
            return conn.execute("SELECT COUNT(*) FROM subscribers WHERE status = 'ACTIVE'").fetchone()[0]

