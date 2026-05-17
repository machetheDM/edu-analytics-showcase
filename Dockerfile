# EduAnalytics Docker Image
# ==========================
# Multi-stage build for a lean production image.
# Supports both the FastAPI server and the PySide6 desktop app.
#
# Build:
#   docker build -t eduanalytics:latest .
#
# Run API server:
#   docker run -p 8000:8000 --env-file .env eduanalytics:latest
#
# Run desktop (requires X11 forwarding on Linux):
#   docker run -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix eduanalytics:latest python main.py

# ── Stage 1: Base with Python 3.13 ───────────────────────────────────────────
FROM python:3.13-slim AS base

WORKDIR /app

# Install system dependencies (Qt6, build tools, postgres client)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libxkbcommon-x11-0 \
    libdbus-1-3 \
    libxcb-* \
    libfontconfig1 \
    libfreetype6 \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libxi6 \
    libxfixes3 \
    libxcursor1 \
    libxinerama1 \
    libxrandr2 \
    libxtst6 \
    libnss3 \
    libasound2 \
    libegl1 \
    build-essential \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# ── Stage 2: Dependencies ────────────────────────────────────────────────────
FROM base AS deps

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Stage 3: Application ─────────────────────────────────────────────────────
FROM deps AS app

# Copy application code
COPY app/ ./app/
COPY api/ ./api/
COPY data/ ./data/
COPY main.py .

# Create model directory
RUN mkdir -p /app/data/models

# Health check for API mode
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=5)" || exit 1

# Default: run FastAPI server
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
