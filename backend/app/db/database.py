"""TerraSentinel Database Layer
PostgreSQL/PostGIS persistence with asyncpg.
"""

import logging
import asyncpg
from typing import AsyncGenerator
from contextlib import asynccontextmanager
from app.config import settings

logger = logging.getLogger("terrasentinel.db")

class DatabaseManager:
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool = None

    async def initialize_pool(self):
        """Create a connection pool."""
        logger.info(f"Initializing asyncpg pool for Postgres")
        self.pool = await asyncpg.create_pool(
            self.database_url,
            min_size=1,
            max_size=10,
            command_timeout=60.0,
            statement_cache_size=0
        )
        logger.info("Database pool initialized successfully.")

    async def close_pool(self):
        if self.pool:
            await self.pool.close()

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[asyncpg.Connection, None]:
        if not self.pool:
            await self.initialize_pool()
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                yield conn

    async def initialize_schema(self):
        """Postgres schema is initialized by external scripts for safety."""
        logger.info("Schema initialization handled separately.")

    async def health_check(self) -> dict:
        """Verify DB connectivity and return basic stats."""
        try:
            async with self.session() as conn:
                ok = await conn.fetchval("SELECT 1")
                feedback_count = await conn.fetchval("SELECT COUNT(*) FROM feedback_reports")
                alerts_count = await conn.fetchval("SELECT COUNT(*) FROM alerts")
                assessments_count = await conn.fetchval("SELECT COUNT(*) FROM research_assessments")
                return {
                    "connected": ok == 1,
                    "db_url": "PostgreSQL configured",
                    "feedback_reports_count": feedback_count,
                    "alerts_count": alerts_count,
                    "assessments_count": assessments_count,
                }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {"connected": False, "error": str(e)}

db_manager = DatabaseManager(settings.DATABASE_URL)
