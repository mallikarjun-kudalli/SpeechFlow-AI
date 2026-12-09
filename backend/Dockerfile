# Production Dockerfile for SpeechFlow AI FastAPI + faster-whisper backend
FROM python:3.12-slim

ARG PRELOAD_WHISPER_MODEL=true
ARG WHISPER_MODEL_SIZE=small

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.cache/huggingface \
    ENVIRONMENT=production \
    DEBUG=false \
    PORT=8000 \
    WHISPER_MODEL_SIZE=${WHISPER_MODEL_SIZE} \
    WHISPER_DEVICE=cpu \
    WHISPER_COMPUTE_TYPE=int8 \
    WHISPER_CPU_THREADS=4 \
    WHISPER_PRELOAD=true

WORKDIR /app

# Install CA certificates for HTTPS (Hugging Face download & managed MySQL TLS)
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install pinned Python runtime dependencies first for Docker layer caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Pre-cache faster-whisper CTranslate2 model weights (Systran/faster-whisper-small)
# Note: Changing WHISPER_MODEL_SIZE in offline mode requires rebuilding the Docker image.
RUN mkdir -p "${HF_HOME}" \
    && if [ "${PRELOAD_WHISPER_MODEL}" = "true" ]; then \
        python -c "from faster_whisper import download_model; download_model('${WHISPER_MODEL_SIZE}')"; \
    fi

# Lock pre-cached images to offline cache lookups so startup never re-downloads weights
ARG HF_HUB_OFFLINE=1
ENV HF_HUB_OFFLINE=${HF_HUB_OFFLINE} \
    WHISPER_LOCAL_FILES_ONLY=${PRELOAD_WHISPER_MODEL}

# Copy application source and Alembic migration scripts
COPY alembic.ini pyproject.toml ./
COPY alembic ./alembic
COPY app ./app

# Run as a non-root user while preserving access to the pre-cached Whisper weights
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3)" || exit 1

# Run Alembic migrations first, then start a single Uvicorn worker preserving proxy headers
CMD alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
