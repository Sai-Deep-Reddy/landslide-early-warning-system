"""TerraSentinel Database Layer
PostgreSQL/PostGIS persistence with asyncpg tuned for serverless runtimes.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional
from urllib.parse import urlparse

import asyncpg

from app.config import settings

logger = logging.getLogger("terrasentinel.db")


def _needs_ssl(database_url: str) -> bool:
    """Require TLS for non-local Postgres connections unless explicitly disabled."""
    if not database_url:
        return False
    lower = database_url.lower()
    if "sslmode=disable" in lower or "ssl=false" in lower:
        return False
    try:
        host = (urlparse(database_url).hostname or "").lower()
    except Exception:
        return True
    return host not in ("localhost", "127.0.0.1", "::1", "")


class DatabaseManager:
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool: Optional[asyncpg.Pool] = None
        self._pool_loop: Optional[asyncio.AbstractEventLoop] = None

    async def initialize_pool(self):
        """Create a serverless-friendly asyncpg connection pool for Postgres."""
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is not configured")
        loop = asyncio.get_running_loop()
        if self.pool is not None and self._pool_loop is loop:
            return
        if self.pool is not None and self._pool_loop is not loop:
            # Event loop changed (e.g., serverless invocation or TestClient).
            # Drop the stale pool reference without awaiting close on a foreign/closed loop.
            logger.info("Detected event-loop change; recreating asyncpg pool.")
            self.pool = None
            self._pool_loop = None

        ssl_mode = "require" if _needs_ssl(self.database_url) else None
        logger.info(f"Initializing asyncpg pool for Postgres (ssl={ssl_mode or 'disabled'})")
        kwargs = {
            "min_size": 0,
            "max_size": 2,
            "command_timeout": 30.0,
            "statement_cache_size": 0,  # Required for Supabase PgBouncer transaction pooler (6543)
        }
        if ssl_mode:
            kwargs["ssl"] = ssl_mode
        self.pool = await asyncpg.create_pool(self.database_url, **kwargs)
        self._pool_loop = loop
        logger.info("Database pool initialized successfully.")

    async def close_pool(self):
        if self.pool is not None:
            loop = asyncio.get_running_loop()
            if self._pool_loop is loop:
                await self.pool.close()
            self.pool = None
            self._pool_loop = None

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[asyncpg.Connection, None]:
        loop = asyncio.get_running_loop()
        if self.pool is None or self._pool_loop is not loop:
            await self.initialize_pool()
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                yield conn

    async def initialize_schema(self):
        """Postgres schema is initialized by external scripts for safety."""
        logger.info("Schema initialization handled separately.")

    async def health_check(self) -> dict:
        """Verify DB connectivity and return basic stats without crashing."""
        if not self.database_url:
            return {
                "connected": False,
                "db_url": "NOT_CONFIGURED",
                "error": "DATABASE_URL environment variable is not set",
            }
        try:
            async with self.session() as conn:
                ok = await conn.fetchval("SELECT 1")
                feedback_count = await conn.fetchval("SELECT COUNT(*) FROM feedback_reports")
                alerts_count = await conn.fetchval("SELECT COUNT(*) FROM alerts")
                assessments_count = await conn.fetchval("SELECT COUNT(*) FROM research_assessments")
                return {
                    "connected": ok == 1,
                    "db_url": "PostgreSQL configured (PostGIS)",
                    "feedback_reports_count": feedback_count,
                    "alerts_count": alerts_count,
                    "assessments_count": assessments_count,
                }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "connected": False,
                "db_url": "PostgreSQL configured (unreachable)",
                "error": str(e),
            }


db_manager = DatabaseManager(settings.DATABASE_URL)
