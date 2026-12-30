"""TerraSentinel Application Configuration
Milestone 5 - Environment-based configuration management
"""

import os
from pathlib import Path
from typing import List
from pydantic import BaseModel, Field

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # C:\Users\saide\OneDrive\Desktop\PS26001
BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent


def load_env_file(env_path: Path):
    """Simple parser for .env files without extra third-party dependencies."""
    if not env_path.exists():
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip("'\"")
            if key not in os.environ:
                os.environ[key] = val


# Load .env if present
load_env_file(BASE_DIR / ".env")


class Settings(BaseModel):
    # Paths
    BASE_DIR: Path = BASE_DIR
    BACKEND_DIR: Path = BACKEND_DIR
    APP_DIR: Path = APP_DIR

    # Project Identity
    PROJECT_NAME: str = "TerraSentinel AI LEWS"
    VERSION: str = "0.5.0-m5"
    DESCRIPTION: str = (
        "TerraSentinel Landslide Early Warning System — Physics & ML Pipeline for the Northeast Region of India."
    )
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

    # Networking
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))
    CORS_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:5500,http://localhost:5173,https://landslide-early-warning-system-sand.vercel.app",
        ).split(",")
        if origin.strip()
    ]
    CORS_ORIGIN_REGEX: str = os.getenv("CORS_ORIGIN_REGEX", r"^https://[a-zA-Z0-9-]+\.vercel\.app$")

    # Database (read from env; empty string disables pool gracefully on unconfigured serverless)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    # Scientific & Operational Governance (LOCKED)
    # The operational warning eligibility MUST remain False until M6 validation
    OPERATIONAL_WARNING_ELIGIBLE: bool = False
    ELIGIBILITY_STATUS: str = "RESEARCH_ONLY"

    # Forecast polling is opt-in. It never substitutes for live observations.
    ENABLE_FORECAST_POLLING: bool = os.getenv("ENABLE_FORECAST_POLLING", "false").lower() in ("true", "1", "yes")
    MONITORING_INTERVAL_SECONDS: int = Field(default=int(os.getenv("MONITORING_INTERVAL_SECONDS", "900")), ge=60, le=86400)

    # Data Provider Flags
    ENABLE_LIVE_TELEMETRY: bool = os.getenv("ENABLE_LIVE_TELEMETRY", "false").lower() in ("true", "1", "yes")
    IMD_GRIDDED_SOURCE_PATH: Path = BASE_DIR / "ml_pipeline" / "features.csv"
    STATIC_DIR: Path = BASE_DIR / "public"


settings = Settings()
