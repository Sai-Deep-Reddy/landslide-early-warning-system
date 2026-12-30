# TerraSentinel Docker Container Specification
# Python 3.14-slim container serving the FastAPI backend and static public/ PWA

FROM python:3.14-slim

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies (runtime + uvicorn)
COPY requirements.txt requirements-local.txt ./
RUN pip install --no-cache-dir -r requirements-local.txt

# Copy backend, API entrypoint, static PWA (public/), artifacts, and model cards
COPY api/ ./api/
COPY backend/ ./backend/
COPY public/ ./public/
COPY artifacts/ ./artifacts/
COPY models/ ./models/

# Environment settings (supply DATABASE_URL via env / docker-compose)
ENV DATABASE_URL=""
ENV ENABLE_FORECAST_POLLING=false
ENV MONITORING_INTERVAL_SECONDS=900
ENV HOST=0.0.0.0
ENV PORT=8000
ENV ENVIRONMENT=production
ENV DEBUG=false
ENV PYTHONPATH=/app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/live || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
