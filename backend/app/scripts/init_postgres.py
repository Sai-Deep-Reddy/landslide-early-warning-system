import asyncio
import csv
import os
from pathlib import Path

import asyncpg

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL environment variable must be set before running init_postgres.py "
        "(e.g. postgresql://user:password@host:6543/postgres)."
    )

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS feedback_reports (
    id SERIAL PRIMARY KEY,
    report_id TEXT UNIQUE NOT NULL,
    reporter_name TEXT NOT NULL,
    contact_info TEXT,
    location_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    observation_type TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    description TEXT,
    rainfall_condition TEXT,
    evidence_url TEXT,
    status TEXT NOT NULL DEFAULT 'RECEIVED',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_assessments (
    id SERIAL PRIMARY KEY,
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
    research_only_flag BOOLEAN NOT NULL DEFAULT TRUE,
    calculation_metadata TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    alert_id TEXT UNIQUE NOT NULL,
    region_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    trigger_source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    operational_warning_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    classification TEXT NOT NULL DEFAULT 'RESEARCH_ONLY',
    summary TEXT NOT NULL,
    payload TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id SERIAL PRIMARY KEY,
    run_id TEXT UNIQUE NOT NULL,
    provider_name TEXT NOT NULL,
    status TEXT NOT NULL,
    records_processed INTEGER NOT NULL DEFAULT 0,
    source_resolution TEXT,
    notes TEXT,
    executed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    detail TEXT,
    timestamp TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscribers (
    id SERIAL PRIMARY KEY,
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

-- New Tables for Regions and Landslides
CREATE TABLE IF NOT EXISTS regions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    cohort TEXT NOT NULL,
    cohort_label TEXT NOT NULL,
    state_or_country TEXT NOT NULL,
    districts_count INTEGER,
    capital TEXT,
    center_latitude REAL NOT NULL,
    center_longitude REAL NOT NULL,
    is_operational_target BOOLEAN NOT NULL,
    notes TEXT NOT NULL,
    geom geometry(Point, 4326)
);

CREATE TABLE IF NOT EXISTS landslides (
    event_id TEXT PRIMARY KEY,
    source_dataset TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    event_date TEXT,
    date_precision TEXT NOT NULL,
    spatial_uncertainty_meters REAL,
    state TEXT NOT NULL,
    district TEXT,
    geographic_cohort TEXT NOT NULL,
    is_training_eligible BOOLEAN NOT NULL,
    is_probable_duplicate BOOLEAN NOT NULL,
    processing_category TEXT NOT NULL,
    training_eligibility BOOLEAN,
    geom geometry(Point, 4326)
);
"""

REGIONS_METADATA = [
    {
        "id": "NER_SIKKIM",
        "name": "Sikkim",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Sikkim, India",
        "districts_count": 6,
        "capital": "Gangtok",
        "center_latitude": 27.5330,
        "center_longitude": 88.5122,
        "is_operational_target": True,
        "notes": "Primary pilot area. High-resolution 30m DEM and 4 validated lithological profiles active.",
    },
    {
        "id": "NER_ARUNACHAL",
        "name": "Arunachal Pradesh",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Arunachal Pradesh, India",
        "districts_count": 26,
        "capital": "Itanagar",
        "center_latitude": 28.2180,
        "center_longitude": 94.7278,
        "is_operational_target": True,
        "notes": "Eastern Himalayan tectonic belt. Regional NEH threshold envelope applies.",
    },
    {
        "id": "NER_ASSAM",
        "name": "Assam",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Assam, India",
        "districts_count": 35,
        "capital": "Dispur",
        "center_latitude": 26.2006,
        "center_longitude": 92.9376,
        "is_operational_target": True,
        "notes": "Brahmaputra valley and southern hill margins (Dima Hasao, Karbi Anglong).",
    },
    {
        "id": "NER_MEGHALAYA",
        "name": "Meghalaya",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Meghalaya, India",
        "districts_count": 12,
        "capital": "Shillong",
        "center_latitude": 25.4670,
        "center_longitude": 91.3662,
        "is_operational_target": True,
        "notes": "Shillong Plateau; high rainfall intensity corridor (Cherrapunji/Mawsynram).",
    },
    {
        "id": "NER_MANIPUR",
        "name": "Manipur",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Manipur, India",
        "districts_count": 16,
        "capital": "Imphal",
        "center_latitude": 24.6637,
        "center_longitude": 93.9063,
        "is_operational_target": True,
        "notes": "Indo-Burma ranges; NH-37 & Tupul landslide corridor.",
    },
    {
        "id": "NER_MIZORAM",
        "name": "Mizoram",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Mizoram, India",
        "districts_count": 11,
        "capital": "Aizawl",
        "center_latitude": 23.1645,
        "center_longitude": 92.9376,
        "is_operational_target": True,
        "notes": "Fold-and-thrust belt; high residual soil landslide susceptibility.",
    },
    {
        "id": "NER_NAGALAND",
        "name": "Nagaland",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Nagaland, India",
        "districts_count": 16,
        "capital": "Kohima",
        "center_latitude": 26.1584,
        "center_longitude": 94.5624,
        "is_operational_target": True,
        "notes": "Disang shales and active neo-tectonic movements along NH-29.",
    },
    {
        "id": "NER_TRIPURA",
        "name": "Tripura",
        "cohort": "COHORT_A_PRIMARY_NER",
        "cohort_label": "Cohort A: Primary Northeast Region",
        "state_or_country": "Tripura, India",
        "districts_count": 8,
        "capital": "Agartala",
        "center_latitude": 23.9408,
        "center_longitude": 91.9882,
        "is_operational_target": True,
        "notes": "Anticlinal ridges; lower Himalayan slope relief.",
    },
    {
        "id": "ADJOINING_DARJEELING_KALIMPONG",
        "name": "Darjeeling & Kalimpong",
        "cohort": "COHORT_B_ADJOINING",
        "cohort_label": "Cohort B: Adjoining Hill Districts",
        "state_or_country": "West Bengal, India",
        "districts_count": 2,
        "capital": "Darjeeling",
        "center_latitude": 27.0410,
        "center_longitude": 88.2663,
        "is_operational_target": True,
        "notes": "Geologically contiguous with South Sikkim (Teesta River Basin). Station-specific threshold (Kalimpong) active.",
    },
    {
        "id": "REF_BHUTAN_BORDER",
        "name": "Bhutan Border Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Bhutan / Transboundary",
        "districts_count": None,
        "capital": "Thimphu",
        "center_latitude": 27.5142,
        "center_longitude": 90.4336,
        "is_operational_target": False,
        "notes": "Transboundary geological reference only. Excluded from Indian operational alert jurisdiction.",
    },
    {
        "id": "REF_NEPAL_BORDER",
        "name": "Eastern Nepal Border Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Nepal / Transboundary",
        "districts_count": None,
        "capital": "Kathmandu",
        "center_latitude": 27.7000,
        "center_longitude": 87.8000,
        "is_operational_target": False,
        "notes": "Kangchenjunga borderlands reference only. Excluded from Indian operational alert jurisdiction.",
    },
    {
        "id": "REF_TIBET_BORDER",
        "name": "Tibet Border / Trans-Himalayan Region",
        "cohort": "COHORT_C_EXTERNAL_REFERENCE",
        "cohort_label": "Cohort C: External Reference",
        "state_or_country": "Tibet Autonomous Region / Transboundary",
        "districts_count": None,
        "capital": "Lhasa",
        "center_latitude": 28.3000,
        "center_longitude": 88.8000,
        "is_operational_target": False,
        "notes": "Trans-Himalayan rain shadow reference only. Excluded from Indian operational alert jurisdiction.",
    }
]

async def main():
    print("Connecting to DB...")
    conn = await asyncpg.connect(DATABASE_URL, ssl="require", statement_cache_size=0)
    print("Executing schema...")
    await conn.execute(SCHEMA_SQL)
    
    print("Inserting regions...")
    for r in REGIONS_METADATA:
        await conn.execute("""
            INSERT INTO regions (id, name, cohort, cohort_label, state_or_country, districts_count, capital, center_latitude, center_longitude, is_operational_target, notes, geom)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, ST_SetSRID(ST_MakePoint($12, $13), 4326))
            ON CONFLICT (id) DO NOTHING
        """, r["id"], r["name"], r["cohort"], r["cohort_label"], r["state_or_country"], r["districts_count"], r["capital"], r["center_latitude"], r["center_longitude"], r["is_operational_target"], r["notes"], r["center_longitude"], r["center_latitude"])
    
    print("Loading landslides...")
    canonical_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "landslides"
        / "processed"
        / "canonical_events.csv"
    )
    if canonical_path.exists():
        with open(canonical_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            events = list(reader)
            print(f"Loaded {len(events)} events from {canonical_path.name}. Inserting in batches...")
            records = []
            for e in events:
                try:
                    lat = float(e.get("latitude") or 0.0)
                    lon = float(e.get("longitude") or 0.0)
                    is_elig = str(e.get("training_eligibility", "")).strip().lower() == "true"
                    acc_raw = e.get("location_accuracy_m")
                    acc_m = float(acc_raw) if acc_raw not in (None, "") else 0.0
                    records.append((
                        e.get("canonical_event_id", ""),
                        e.get("source_id", ""),
                        str(e.get("source_record_id", "")),
                        lat,
                        lon,
                        e.get("event_date_start") or None,
                        e.get("event_date_precision") or "unknown",
                        acc_m,
                        e.get("administrative_state") or "Unknown",
                        e.get("district") or None,
                        e.get("geographic_cohort") or "Cohort_A_Primary_NER",
                        is_elig,
                        (e.get("deduplication_status") == "probable_duplicate"),
                        e.get("processing_category") or "unclassified",
                        is_elig,
                        lon,
                        lat,
                    ))
                except Exception as ex:
                    print(f"Error parsing event {e.get('canonical_event_id')}: {ex}")
            insert_sql = """
                INSERT INTO landslides (
                    event_id, source_dataset, source_record_id, latitude, longitude,
                    event_date, date_precision, spatial_uncertainty_meters, state, district,
                    geographic_cohort, is_training_eligible, is_probable_duplicate,
                    processing_category, training_eligibility, geom
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, ST_SetSRID(ST_MakePoint($16, $17), 4326))
                ON CONFLICT (event_id) DO NOTHING
            """
            batch_size = 500
            for i in range(0, len(records), batch_size):
                await conn.executemany(insert_sql, records[i:i + batch_size])
            total_in_db = await conn.fetchval("SELECT count(*)::int FROM landslides")
            print(f"Processed {len(records)} events; total rows in landslides = {total_in_db}.")
    else:
        print(f"{canonical_path} not found!")

    await conn.close()
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())