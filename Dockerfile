# TerraSentinel Docker Container Specification
# Lightweight Python 3.14-slim container for Windows/Linux deployment (matches the tested runtime)

FROM python:3.14-slim

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend, artifacts, frontend and ML code
COPY backend/ ./backend/
COPY artifacts/ ./artifacts/
COPY frontend/ ./frontend/
COPY ml_pipeline/ ./ml_pipeline/

# Persistence directory
RUN mkdir -p /app/runtime
ENV DATABASE_PATH=/app/runtime/terrasentinel.db
ENV ENABLE_FORECAST_POLLING=false
ENV MONITORING_INTERVAL_SECONDS=900

# Environment settings
ENV HOST=0.0.0.0
ENV PORT=8000
ENV ENVIRONMENT=production
ENV DEBUG=false
ENV PYTHONPATH=/app/backend

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/live || exit 1

# Start command
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
