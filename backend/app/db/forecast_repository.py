"""Persist forecast snapshots separately from rainfall observations and alerts."""
import json
from app.db.database import db_manager

class ForecastSnapshotRepository:
    @staticmethod
    async def save(run_id, completed_at, records):
        async with db_manager.session() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS forecast_snapshots (
                    run_id TEXT NOT NULL,
                    station_id TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (run_id, station_id)
                );
                CREATE INDEX IF NOT EXISTS forecast_latest ON forecast_snapshots(station_id, completed_at);
            """)
            for record in records:
                payload = dict(record)
                payload.update(data_category="NUMERICAL_WEATHER_FORECAST", is_observed_rainfall=False,
                               operational_warning_eligible=False)
                await conn.execute("INSERT INTO forecast_snapshots VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING",
                             run_id, record["station_id"], completed_at, json.dumps(payload, allow_nan=False))

    @staticmethod
    async def latest():
        async with db_manager.session() as conn:
            exists = await conn.fetchval("SELECT 1 FROM information_schema.tables WHERE table_name = 'forecast_snapshots'")
            if not exists:
                return []
            rows = await conn.fetch("""
                SELECT station_id, completed_at, payload FROM (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY station_id ORDER BY completed_at DESC, run_id DESC) AS rn
                    FROM forecast_snapshots
                ) t WHERE rn=1 ORDER BY station_id
            """)
            return [{"station_id": row["station_id"], "scan_completed_at": row["completed_at"],
                     "forecast": json.loads(row["payload"])} for row in rows]
