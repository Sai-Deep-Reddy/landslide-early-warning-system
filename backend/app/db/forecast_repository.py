"""Persist forecast snapshots separately from rainfall observations and alerts."""
import json
from app.db.database import db_manager

SCHEMA = """
CREATE TABLE IF NOT EXISTS forecast_snapshots (
    run_id TEXT NOT NULL,
    station_id TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (run_id, station_id)
);
CREATE INDEX IF NOT EXISTS forecast_latest ON forecast_snapshots(station_id, completed_at);
"""

class ForecastSnapshotRepository:
    @staticmethod
    def save(run_id, completed_at, records):
        with db_manager.session() as conn:
            conn.executescript(SCHEMA)
            for record in records:
                payload = dict(record)
                payload.update(data_category="NUMERICAL_WEATHER_FORECAST", is_observed_rainfall=False,
                               operational_warning_eligible=False)
                conn.execute("INSERT OR IGNORE INTO forecast_snapshots VALUES (?, ?, ?, ?)",
                             (run_id, record["station_id"], completed_at, json.dumps(payload, allow_nan=False)))

    @staticmethod
    def latest():
        with db_manager.session() as conn:
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='forecast_snapshots'").fetchone()
            if not exists:
                return []
            rows = conn.execute("""
                SELECT station_id, completed_at, payload FROM (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY station_id ORDER BY completed_at DESC, run_id DESC) AS rn
                    FROM forecast_snapshots
                ) WHERE rn=1 ORDER BY station_id
            """).fetchall()
            return [{"station_id": row["station_id"], "scan_completed_at": row["completed_at"],
                     "forecast": json.loads(row["payload"])} for row in rows]
