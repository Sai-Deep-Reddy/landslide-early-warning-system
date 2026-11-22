"""TerraSentinel Database Layer
SQLite persistence with WAL mode, parameterized queries, and PostgreSQL migration readiness.
"""

import sqlite3
import logging
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator
from app.config import settings

logger = logging.getLogger("terrasentinel.db")

SCHEMA_SQL = """
-- User Submitted Field Reports / Ground Feedback
CREATE TABLE IF NOT EXISTS feedback_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id TEXT UNIQUE NOT NULL,
    reporter_name TEXT NOT NULL,
    contact_info TEXT,
    location_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    observation_type TEXT NOT NULL, -- 'landslide_occurrence', 'slope_crack', 'rockfall', 'culvert_blockage', 'dry_slope'
    event_timestamp TEXT NOT NULL,
    description TEXT,
    rainfall_condition TEXT,         -- 'heavy_downpour', 'moderate_rain', 'light_drizzle', 'clear'
    evidence_url TEXT,
    status TEXT NOT NULL DEFAULT 'RECEIVED', -- 'RECEIVED', 'UNDER_REVIEW', 'VERIFIED', 'REJECTED'
    created_at TEXT NOT NULL
);

-- Research Mode Infiltration & Stability Calculations
CREATE TABLE IF NOT EXISTS research_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_id TEXT UNIQUE NOT NULL,
    location_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    slope_degrees REAL NOT NULL,
    lithology_code TEXT NOT NULL,
    rainfall_duration_hours REAL NOT NULL,
    rainfall_intensity_mm_h REAL NOT NULL,
    factor_of_safety REAL NOT NULL,
    failure_probability REAL NOT NULL,
    research_only_flag INTEGER NOT NULL DEFAULT 1,
    calculation_metadata TEXT, -- JSON string
    created_at TEXT NOT NULL
);

-- System Alert Records (Strictly Research-Only)
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT UNIQUE NOT NULL,
    region_id TEXT NOT NULL,
    severity TEXT NOT NULL, -- 'ADVISORY', 'WATCH', 'WARNING' (strictly research advisory)
    trigger_source TEXT NOT NULL, -- 'MONGA_2026', 'DIKSHIT_2020', 'CAINE_1980', 'PHYSICS_IVERSON'
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    operational_warning_eligible INTEGER NOT NULL DEFAULT 0, -- STRICTLY 0 (FALSE)
    classification TEXT NOT NULL DEFAULT 'RESEARCH_ONLY',
    summary TEXT NOT NULL,
    payload TEXT, -- JSON string with evaluation details
    created_at TEXT NOT NULL
);

-- Ingestion Run Audits
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT UNIQUE NOT NULL,
    provider_name TEXT NOT NULL,
    status TEXT NOT NULL, -- 'SUCCESS', 'FAILED', 'NOT_CONFIGURED', 'PARTIAL'
    records_processed INTEGER NOT NULL DEFAULT 0,
    source_resolution TEXT,
    notes TEXT,
    executed_at TEXT NOT NULL
);

-- System Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    detail TEXT,
    timestamp TEXT NOT NULL
);

-- Alert Notification Subscribers (SMS / WhatsApp)
CREATE TABLE IF NOT EXISTS subscribers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subscriber_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    phone_number TEXT NOT NULL UNIQUE,
    channel TEXT NOT NULL DEFAULT 'SMS',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_feedback_timestamp ON feedback_reports(created_at);
CREATE INDEX IF NOT EXISTS idx_alerts_region ON alerts(region_id);
CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts(created_at);
CREATE INDEX IF NOT EXISTS idx_assessments_created ON research_assessments(created_at);
"""


class DatabaseManager:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Self-initialize schema on startup
        self.initialize_schema()

    def get_connection(self) -> sqlite3.Connection:
        """Create a connection with WAL mode and foreign key constraints."""
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    @contextmanager
    def session(self) -> Generator[sqlite3.Connection, None, None]:
        conn = self.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_schema(self):
        """Execute DDL schema initialization."""
        logger.info(f"Initializing database schema at {self.db_path}")
        with self.session() as conn:
            conn.executescript(SCHEMA_SQL)
        logger.info("Database schema initialized successfully.")

    def health_check(self) -> dict:
        """Verify DB connectivity and return basic stats."""
        try:
            with self.session() as conn:
                cur = conn.execute("SELECT 1 AS ok")
                row = cur.fetchone()
                feedback_count = conn.execute("SELECT COUNT(*) FROM feedback_reports").fetchone()[0]
                alerts_count = conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
                assessments_count = conn.execute("SELECT COUNT(*) FROM research_assessments").fetchone()[0]
                return {
                    "connected": row[0] == 1,
                    "db_path": str(self.db_path),
                    "feedback_reports_count": feedback_count,
                    "alerts_count": alerts_count,
                    "assessments_count": assessments_count,
                }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {"connected": False, "error": str(e), "db_path": str(self.db_path)}


db_manager = DatabaseManager(settings.DATABASE_PATH)
