"""TerraSentinel Data Repositories
Data access object patterns for Postgres using asyncpg.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from app.db.database import db_manager

class FeedbackRepository:
    @staticmethod
    async def create(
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
        async with db_manager.session() as conn:
            await conn.execute(
                """
                INSERT INTO feedback_reports (
                    report_id, reporter_name, contact_info, location_name,
                    latitude, longitude, observation_type, event_timestamp,
                    description, rainfall_condition, evidence_url, status, created_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, 'RECEIVED', $12)
                """,
                report_id, reporter_name, contact_info, location_name,
                latitude, longitude, observation_type, event_timestamp,
                description, rainfall_condition, evidence_url, now
            )
        return await FeedbackRepository.get_by_id(report_id)

    @staticmethod
    async def get_by_id(report_id: str) -> Optional[Dict[str, Any]]:
        async with db_manager.session() as conn:
            row = await conn.fetchrow("SELECT * FROM feedback_reports WHERE report_id = $1", report_id)
            return dict(row) if row else None

    @staticmethod
    async def list_all(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        async with db_manager.session() as conn:
            rows = await conn.fetch(
                "SELECT * FROM feedback_reports ORDER BY created_at DESC LIMIT $1 OFFSET $2",
                limit, offset
            )
            return [dict(r) for r in rows]

    @staticmethod
    async def count() -> int:
        async with db_manager.session() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM feedback_reports")


class AlertRepository:
    @staticmethod
    async def create(
        region_id: str,
        severity: str,
        trigger_source: str,
        summary: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        alert_id = f"alt_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        payload_str = json.dumps(payload or {})
        async with db_manager.session() as conn:
            await conn.execute(
                """
                INSERT INTO alerts (
                    alert_id, region_id, severity, trigger_source, status,
                    operational_warning_eligible, classification, summary, payload, created_at
                ) VALUES ($1, $2, $3, $4, 'ACTIVE', FALSE, 'RESEARCH_ONLY', $5, $6, $7)
                """,
                alert_id, region_id, severity, trigger_source,
                summary, payload_str, now
            )
        return await AlertRepository.get_by_id(alert_id)

    @staticmethod
    async def get_by_id(alert_id: str) -> Optional[Dict[str, Any]]:
        async with db_manager.session() as conn:
            row = await conn.fetchrow("SELECT * FROM alerts WHERE alert_id = $1", alert_id)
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
    async def list_all(
        region_id: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM alerts WHERE 1=1"
        params = []
        if region_id:
            params.append(region_id)
            query += f" AND region_id = ${len(params)}"
        if severity:
            params.append(severity)
            query += f" AND severity = ${len(params)}"
        
        params.append(limit)
        query += f" ORDER BY created_at DESC LIMIT ${len(params)}"
        params.append(offset)
        query += f" OFFSET ${len(params)}"

        async with db_manager.session() as conn:
            rows = await conn.fetch(query, *params)
            results = []
            for r in rows:
                d = dict(r)
                d["operational_warning_eligible"] = bool(d["operational_warning_eligible"])
                try:
                    d["payload"] = json.loads(d["payload"]) if d["payload"] else {}
                except Exception:
                    pass
                results.append(d)
            return results

    @staticmethod
    async def count() -> int:
        async with db_manager.session() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM alerts")


class ResearchAssessmentRepository:
    @staticmethod
    async def create(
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
        async with db_manager.session() as conn:
            await conn.execute(
                """
                INSERT INTO research_assessments (
                    assessment_id, location_name, latitude, longitude,
                    slope_degrees, lithology_code, rainfall_duration_hours,
                    rainfall_intensity_mm_h, factor_of_safety, failure_probability,
                    research_only_flag, calculation_metadata, created_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, TRUE, $11, $12)
                """,
                assessment_id, location_name, latitude, longitude,
                slope_degrees, lithology_code, rainfall_duration_hours,
                rainfall_intensity_mm_h, factor_of_safety, failure_probability,
                meta_str, now
            )
        return await ResearchAssessmentRepository.get_by_id(assessment_id)

    @staticmethod
    async def get_by_id(assessment_id: str) -> Optional[Dict[str, Any]]:
        async with db_manager.session() as conn:
            row = await conn.fetchrow("SELECT * FROM research_assessments WHERE assessment_id = $1", assessment_id)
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
    async def list_all(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        async with db_manager.session() as conn:
            rows = await conn.fetch(
                "SELECT * FROM research_assessments ORDER BY created_at DESC LIMIT $1 OFFSET $2",
                limit, offset
            )
            items = []
            for r in rows:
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
    async def log_run(
        provider_name: str,
        status: str,
        records_processed: int = 0,
        source_resolution: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        run_id = f"ing_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        async with db_manager.session() as conn:
            await conn.execute(
                """
                INSERT INTO ingestion_runs (
                    run_id, provider_name, status, records_processed,
                    source_resolution, notes, executed_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                run_id, provider_name, status, records_processed,
                source_resolution, notes, now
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
    async def list_runs(limit: int = 20) -> List[Dict[str, Any]]:
        async with db_manager.session() as conn:
            rows = await conn.fetch("SELECT * FROM ingestion_runs ORDER BY executed_at DESC LIMIT $1", limit)
            return [dict(r) for r in rows]


class AuditRepository:
    @staticmethod
    async def record(action: str, actor: str = "system", detail: Optional[str] = None):
        now = datetime.now(timezone.utc).isoformat()
        async with db_manager.session() as conn:
            await conn.execute(
                "INSERT INTO audit_logs (action, actor, detail, timestamp) VALUES ($1, $2, $3, $4)",
                action, actor, detail, now
            )


class SubscriberRepository:
    @staticmethod
    async def add(name: str, phone_number: str, channel: str = "SMS") -> Dict[str, Any]:
        sub_id = f"sub_{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc).isoformat()
        async with db_manager.session() as conn:
            await conn.execute(
                """
                INSERT INTO subscribers (subscriber_id, name, phone_number, channel, status, created_at)
                VALUES ($1, $2, $3, $4, 'ACTIVE', $5)
                ON CONFLICT(phone_number) DO UPDATE SET name = EXCLUDED.name, status = 'ACTIVE'
                """,
                sub_id, name, phone_number, channel, now
            )
        return {"subscriber_id": sub_id, "name": name, "phone_number": phone_number, "channel": channel, "status": "ACTIVE"}

    @staticmethod
    async def list_all() -> List[Dict[str, Any]]:
        async with db_manager.session() as conn:
            rows = await conn.fetch("SELECT subscriber_id, name, phone_number, channel, status, created_at FROM subscribers WHERE status = 'ACTIVE'")
            return [dict(r) for r in rows]

    @staticmethod
    async def remove(phone_number: str) -> bool:
        async with db_manager.session() as conn:
            result = await conn.execute("DELETE FROM subscribers WHERE phone_number = $1", phone_number)
            return result != "DELETE 0"

    @staticmethod
    async def count() -> int:
        async with db_manager.session() as conn:
            return await conn.fetchval("SELECT COUNT(*) FROM subscribers WHERE status = 'ACTIVE'")

class RegionsRepository:
    @staticmethod
    async def list_all() -> List[Dict[str, Any]]:
        async with db_manager.session() as conn:
            rows = await conn.fetch("SELECT * FROM regions")
            return [dict(r) for r in rows]

class LandslidesRepository:
    @staticmethod
    async def list_all(cohort: Optional[str] = None, state: Optional[str] = None, training_eligible_only: bool = False, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        query = "SELECT * FROM landslides WHERE 1=1"
        params = []
        if training_eligible_only:
            query += " AND is_training_eligible = TRUE"
        if cohort:
            params.append(cohort.upper())
            query += f" AND UPPER(geographic_cohort) = ${len(params)}"
        if state:
            params.append(f"%{state.lower()}%")
            query += f" AND LOWER(state) LIKE ${len(params)}"
        
        params.append(limit)
        query += f" LIMIT ${len(params)}"
        params.append(offset)
        query += f" OFFSET ${len(params)}"

        async with db_manager.session() as conn:
            rows = await conn.fetch(query, *params)
            return [dict(r) for r in rows]

    @staticmethod
    async def count(cohort: Optional[str] = None, state: Optional[str] = None, training_eligible_only: bool = False) -> int:
        query = "SELECT COUNT(*) FROM landslides WHERE 1=1"
        params = []
        if training_eligible_only:
            query += " AND is_training_eligible = TRUE"
        if cohort:
            params.append(cohort.upper())
            query += f" AND UPPER(geographic_cohort) = ${len(params)}"
        if state:
            params.append(f"%{state.lower()}%")
            query += f" AND LOWER(state) LIKE ${len(params)}"
        
        async with db_manager.session() as conn:
            return await conn.fetchval(query, *params)

