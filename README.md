# SpeechFlow AI

**Your multilingual speech-to-text assistant.**

SpeechFlow AI is a full-stack multilingual speech-to-text web application featuring a dark-mode React + TypeScript SaaS workspace and a FastAPI + SQLAlchemy 2.x + MySQL backend.

> **Implemented Full-Stack Capabilities:**
> - **Phase 1**: Repository architecture, environment-based configuration, FastAPI service foundation, and `GET /api/health`.
> - **Phase 2**: Dark-charcoal React + Tailwind CSS SaaS application shell (`New Transcription`, `History`, `Settings` routes), responsive sidebar, language selector, recording workspace controls, and live backend health status.
> - **Phase 3**: Python `3.12.13` runtime via `uv`, SQLAlchemy 2.x + PyMySQL persistence layer, Alembic migrations, `transcriptions` entity, and full CRUD/search/pagination REST API (`/api/transcriptions`).
> - **Phase 4**: Real speech-to-text inference via `faster-whisper` (`CTranslate2`) and `PyAV` audio decoding (`POST /api/transcriptions/transcribe`) with CPU `int8` configuration and singleton model loading.
> - **Phase 5**: Browser `MediaRecorder` microphone capture, Web Audio waveform monitoring, and WebSocket near-real-time rolling-window transcription (`/api/transcriptions/ws`).
> - **Phase 6**: End-to-end save workflow after completed recordings (title editing, duplicate-save prevention, error retry) and database-backed History Dashboard (pagination, full-text search, language filtering, edit preserving `created_at`, and delete confirmation).
> - **Phases 7–8**: Live MySQL / TiDB Cloud TLS verification, production Dockerfile (`alembic upgrade head` + single-worker Uvicorn), WebSocket Origin hardening, `/api/health/ready`, and Vercel/Render deployment configuration.

---

## Technology Stack

### Frontend
- **React** `19.3.1` & **React Router** `7.18.7`
- **TypeScript** `5.9.3`
- **Vite** `6.4.6`
- **Tailwind CSS** `4.3.5` (`@tailwindcss/vite`)
- **Lucide React** `1.89.0`

### Backend, Database & Speech AI
- **Python** `3.12.13` (managed with `uv`)
- **FastAPI** `0.165.2` & **Starlette** `1.10.0`
- **Uvicorn** `0.56.0` (`uvicorn[standard]`) & **python-multipart** `0.0.34`
- **Pydantic** `2.14.4` & **Pydantic Settings** `2.16.4`
- **SQLAlchemy** `2.1.10` & **Alembic** `1.20.1`
- **PyMySQL** `1.2.4` & **cryptography** `51.0.1`
- **MySQL** `8.4` (compatible with MySQL `8.0+`)
- **faster-whisper** `1.2.1`, **ctranslate2** `4.9.2`, & **PyAV** `18.1.1` (bundles FFmpeg decoding libraries)
- **Pytest** `9.2.0` & **httpx** `0.28.1`

### Future Extensions
- Optional multi-user authentication / workspace isolation

---

## Project Structure

```text
SpeechFlow-AI/
│
├── frontend/
│   ├── public/
│   │   └── favicon.svg
│   ├── src/
│   │   ├── assets/
│   │   │   └── speechflow-mark.svg
│   │   ├── components/
│   │   │   ├── common/
│   │   │   │   ├── BackendStatusPill.tsx
│   │   │   │   ├── EmptyState.tsx
│   │   │   │   └── PageHeader.tsx
│   │   │   ├── history/
│   │   │   │   ├── DeleteConfirmModal.tsx
│   │   │   │   ├── HistoryEditModal.tsx
│   │   │   │   └── HistoryRecordList.tsx
│   │   │   ├── layout/
│   │   │   │   ├── AppShell.tsx
│   │   │   │   └── Sidebar.tsx
│   │   │   ├── recording/
│   │   │   │   ├── LanguageSelector.tsx
│   │   │   │   ├── RecordingPanel.tsx
│   │   │   │   └── WaveformVisualizer.tsx
│   │   │   └── transcription/
│   │   │       └── TranscriptionPanel.tsx
│   │   ├── hooks/
│   │   │   ├── useHealthCheck.ts
│   │   │   └── useRealtimeTranscription.ts
│   │   ├── pages/
│   │   │   ├── HistoryPage.tsx
│   │   │   ├── HomePage.tsx
│   │   │   └── SettingsPage.tsx
│   │   ├── services/
│   │   │   ├── healthService.ts
│   │   │   └── transcriptionService.ts
│   │   ├── types/
│   │   │   ├── health.ts
│   │   │   └── transcription.ts
│   │   ├── utils/
│   │   │   ├── audioSupport.ts
│   │   │   ├── cn.ts
│   │   │   ├── env.ts
│   │   │   └── format.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vercel.json
│   └── vite.config.ts
│
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── 0001_create_transcriptions_table.py
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── exceptions.py
│   │   │   └── logging.py
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── transcription.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── health.py
│   │   │   └── transcriptions.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── error.py
│   │   │   ├── health.py
│   │   │   ├── transcription.py
│   │   │   └── websocket.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── audio_service.py
│   │   │   ├── streaming_service.py
│   │   │   ├── transcription_service.py
│   │   │   └── whisper_service.py
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_health.py
│   │   ├── test_transcriptions.py
│   │   ├── test_websocket_transcribe.py
│   │   └── test_whisper_transcribe.py
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── requirements.txt
│
├── .dockerignore
├── .env.example
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Node.js** 20+ and **npm** (verified with Node `v24.15.0` and npm `11.12.1`)
- **uv** (`0.11+`) or **Python 3.12** (`cpython-3.12.13`, verified for compatibility with `faster-whisper` and `CTranslate2`)
- **MySQL 8.4** (or **MySQL 8.0+**) installed locally on Windows (Docker is not required)

---

## Python 3.12 Setup (Windows PowerShell)

1. Install Python 3.12 using `uv` (if not already installed):

   ```powershell
   uv python install 3.12
   ```

2. Create and activate an isolated Python 3.12 virtual environment in `backend/`:

   ```powershell
   cd backend
   uv venv .venv --python 3.12 --seed
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks `Activate.ps1` due to execution policy, run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

3. Install pinned backend dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

---

## Local MySQL Setup on Windows

If Docker is not installed, connect to a locally installed MySQL 8.4 (or MySQL 8.0+) server:

1. **Install MySQL Community Server** (via MySQL Installer for Windows) if not already installed, and verify the Windows service is running:

   ```powershell
   Get-Service -Name "*mysql*"
   ```

   If stopped, start the service (from an elevated PowerShell or Services console):

   ```powershell
   Start-Service MySQL80
   ```

2. **Create the application database and dedicated user** using MySQL Shell, MySQL Workbench, or `mysql.exe` (using `utf8mb4` so English, Hindi, Kannada, and other Unicode transcripts store cleanly):

   ```sql
   CREATE DATABASE IF NOT EXISTS speechflow_ai
     CHARACTER SET utf8mb4
     COLLATE utf8mb4_unicode_ci;

   CREATE USER IF NOT EXISTS 'speechflow_user'@'localhost'
     IDENTIFIED BY 'your_strong_local_password';
   CREATE USER IF NOT EXISTS 'speechflow_user'@'127.0.0.1'
     IDENTIFIED BY 'your_strong_local_password';

   GRANT ALL PRIVILEGES ON speechflow_ai.* TO 'speechflow_user'@'localhost';
   GRANT ALL PRIVILEGES ON speechflow_ai.* TO 'speechflow_user'@'127.0.0.1';
   FLUSH PRIVILEGES;
   ```

---

## Environment Configuration

Copy `.env.example` to `.env` in the repository root (`SpeechFlow-AI/`):

```powershell
Copy-Item .env.example .env
```

Update the database settings in `.env` (never commit `.env`):

```env
# Provide either a full DATABASE_URL or leave it blank to build from DB_* settings
DATABASE_URL=
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=speechflow_ai
DB_USER=speechflow_user
DB_PASSWORD=your_strong_local_password
# Whisper speech recognition settings (CPU-friendly defaults)
WHISPER_MODEL_SIZE=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
WHISPER_CPU_THREADS=4
WHISPER_PRELOAD=false
WHISPER_MAX_CONCURRENT_INFERENCES=1
MAX_AUDIO_FILE_SIZE_MB=25

# WebSocket streaming limits & rolling window
WS_CHUNK_INTERVAL_MS=1500
WS_INFER_INTERVAL_SECONDS=2.0
WS_ROLLING_WINDOW_SECONDS=12.0
WS_OVERLAP_SECONDS=2.0
WS_MAX_SESSION_DURATION_SECONDS=300
WS_MAX_SESSION_BYTES=26214400
WS_MAX_CHUNK_BYTES=2097152
WS_MAX_CONCURRENT_SESSIONS=2
```

- When `DATABASE_URL` is left empty, `Settings.resolved_database_url` constructs a `mysql+pymysql://` URL with URL-encoded credentials and `charset=utf8mb4`.
- When `DATABASE_URL` is provided, it overrides the individual `DB_*` fields directly.
- Note: On first real transcription request (or startup if `WHISPER_PRELOAD=true`), `faster-whisper` downloads the configured CTranslate2 weights (e.g., `Systran/faster-whisper-small`) to the local Hugging Face cache once and reuses the singleton model across requests.

---

## Running Database Migrations (Alembic)

Alembic reads database settings dynamically from `.env` via `backend/alembic/env.py`.

From `backend/` with `.venv` activated:

- **Apply all migrations to MySQL**:

  ```powershell
  alembic upgrade head
  ```

- **Check current applied revision**:

  ```powershell
  alembic current
  ```

- **Preview generated MySQL DDL without connecting**:

  ```powershell
  alembic upgrade head --sql
  ```

- **Rollback the latest migration** (if needed):

  ```powershell
  alembic downgrade -1
  ```

---

## Running the Application

### Start the Backend (FastAPI + Uvicorn)
From `backend/` with `.venv` activated:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API base URL: `http://127.0.0.1:8000`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### Start the Frontend (Vite Dev Server)
From `frontend/`:

```powershell
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`
- Local preview/testing build (uses `--mode preview` because Vite reserves `"local"` for `.env.local` files; allows localhost `VITE_API_BASE_URL` from `.env`):

  ```powershell
  npm run build -- --mode preview
  ```

- Production build (requires a non-localhost `VITE_API_BASE_URL`, or empty string `""` when behind a same-origin reverse proxy):

  ```powershell
  $env:VITE_API_BASE_URL="https://api.your-backend-domain.com"
  npm run build
  ```

---

## API Endpoint Documentation

### 1. Health & Readiness Checks
- **`GET /api/health`** (`200 OK`) — lightweight liveness probe:

```json
{
  "status": "healthy",
  "application": "SpeechFlow AI"
}
```

- **`GET /api/health/ready`** (`200 OK` when database reachable, or `503 Service Unavailable`) — readiness probe reporting MySQL connectivity and whether the Whisper model is loaded:

```json
{
  "status": "ready",
  "application": "SpeechFlow AI",
  "database": "connected",
  "whisper_loaded": true
}
```

### 2. Create Transcription
- **`POST /api/transcriptions`** (`201 Created`)

Request body:

```json
{
  "title": "Architecture Review",
  "transcription_text": "Discussed multilingual Whisper streaming architecture.",
  "language": "en",
  "duration_seconds": 48.5
}
```

Validation rules:
- `title`: required, non-whitespace string (`1..255` chars)
- `transcription_text`: required, non-whitespace string
- `language`: normalized lowercase language code (e.g. `auto`, `en`, `hi`, `kn`)
- `duration_seconds`: finite non-negative float (`0..86400`)

### 3. List Transcription History
- **`GET /api/transcriptions`** (`200 OK`)

Query parameters:
- `page` (default `1`, `>= 1`)
- `page_size` (default `20`, `1..100`)
- `search` (optional case-insensitive match against `title` or `transcription_text`)
- `language` (optional exact language code filter)

Response (`200 OK`, ordered most recent first):

```json
{
  "items": [
    {
      "id": "b7b0e83e-6c9a-4f38-8d2e-4f160d6cf4c1",
      "title": "Architecture Review",
      "transcription_text": "Discussed multilingual Whisper streaming architecture.",
      "language": "en",
      "duration_seconds": 48.5,
      "created_at": "2026-12-09T01:15:00Z",
      "updated_at": "2026-12-09T01:15:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

### 4. Retrieve Single Transcription
- **`GET /api/transcriptions/{id}`** (`200 OK`, or `404 Not Found`)

### 5. Update Transcription
- **`PUT /api/transcriptions/{id}`** (`200 OK`, `404 Not Found`, or `422 Unprocessable Content`)

Request body (`title` and `transcription_text` required; `language` and `duration_seconds` optional):

```json
{
  "title": "Architecture Review — Final",
  "transcription_text": "Updated summary after engineering review."
}
```

### 6. Delete Transcription
- **`DELETE /api/transcriptions/{id}`** (`204 No Content`, or `404 Not Found`)

### 7. Transcribe Audio Upload (Whisper AI)
- **`POST /api/transcriptions/transcribe`** (`200 OK`, `multipart/form-data`)

Form fields:
- `file` (required): audio file (`.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`, `.flac`, up to `MAX_AUDIO_FILE_SIZE_MB`)
- `language` (optional, default `auto`): `auto` for automatic detection, or an explicit language code such as `en`, `hi`, or `kn` (preserves spoken language; does not translate)

Response (`200 OK`, not persisted automatically to DB):

```json
{
  "transcription_text": "Hello, welcome to SpeechFlow AI.",
  "detected_language": "en",
  "language_probability": 0.9977,
  "duration_seconds": 7.803,
  "processing_time_seconds": 2.575
}
```

### 8. Near-Real-Time Microphone WebSocket Endpoint
- **`WS /api/transcriptions/ws`** (e.g. `ws://127.0.0.1:8000/api/transcriptions/ws`)

#### Near-Real-Time Architecture & Chunking Strategy
Whisper is an encoder-decoder sequence model rather than a native token-by-token streaming ASR engine. SpeechFlow AI implements **near-real-time rolling-window transcription**:
1. The browser requests microphone permission via `navigator.mediaDevices.getUserMedia` only on explicit user action, detects a supported `MediaRecorder` MIME type (`audio/webm;codecs=opus`, `audio/webm`, `audio/ogg;codecs=opus`, or `audio/mp4`), and opens the WebSocket.
2. The client sends a JSON `start` message with language preference (`auto`, `en`, `hi`, `kn`) and `mime_type`, receives `ready`, and streams binary audio chunks every `WS_CHUNK_INTERVAL_MS` (`1500ms`).
3. The backend appends compressed audio bytes to an isolated per-session temporary file (capped by `WS_MAX_SESSION_BYTES` and `WS_MAX_SESSION_DURATION_SECONDS`) and decodes the growing stream to `16kHz` mono PCM using `PyAV`.
4. Every `WS_INFER_INTERVAL_SECONDS` (`2.0s`) of new speech, `faster-whisper` runs off the `asyncio` event loop over the active rolling window (`WS_ROLLING_WINDOW_SECONDS = 12.0s`). Once the window exceeds `12.0s`, stable leading segments are committed while retaining a `WS_OVERLAP_SECONDS` (`2.0s`) overlap and running suffix-prefix word deduplication so boundary words are neither lost nor repeated.
5. On `stop`, the browser flushes the final audio chunk, releases all microphone tracks immediately, and sends `{"type": "stop"}`. The backend runs a final Whisper pass over trailing audio and returns `final_transcript`.

### 9. Recording Save Workflow & History Dashboard
- **Explicit Save Only**: Partial rolling transcripts are never auto-saved, and empty/no-speech sessions keep saving disabled. Once a recording finishes with recognized speech, the user can edit the generated title and click **Save Transcription** (`POST /api/transcriptions`).
- **Duplicate-Save & Failure Protection**: Repeated clicks while saving or after completion are ignored for the active session, and failed saves keep both the edited title and transcript visible for immediate retry.
- **History Dashboard (`/history`)**: Powered directly by `GET /api/transcriptions`, `PUT /api/transcriptions/{id}`, and `DELETE /api/transcriptions/{id}` with newest-first ordering, backend pagination (`page`, `page_size`), debounced search across titles and transcripts, language filtering (`auto`, `en`, `hi`, `kn`), editable modal dialog (preserving `created_at`), and delete confirmation modal.

#### WebSocket Message Protocol

Client → Server:
- **`start`** (JSON text frame):
  ```json
  { "type": "start", "language": "auto", "mime_type": "audio/webm;codecs=opus" }
  ```
- **`audio`** (Binary WebSocket frame — preferred raw `MediaRecorder` `Blob`; JSON `{"type": "audio", "data": "<base64>"}` is also accepted)
- **`stop`** (JSON text frame):
  ```json
  { "type": "stop" }
  ```

Server → Client (JSON text frames):
- **`ready`**: `{ "type": "ready", "session_id": "...", "language": "auto", "mime_type": "audio/webm;codecs=opus", "chunk_interval_ms": 1500, "max_duration_seconds": 300 }`
- **`status`**: `{ "type": "status", "session_id": "...", "status": "recording", "message": "..." }`
- **`partial_transcript`**: `{ "type": "partial_transcript", "session_id": "...", "text": "...", "committed_text": "...", "partial_text": "...", "detected_language": "en", "language_probability": 0.99, "duration_seconds": 3.4, "processing_time_seconds": 1.4 }`
- **`final_transcript`**: `{ "type": "final_transcript", "session_id": "...", "text": "...", "detected_language": "en", "language_probability": 0.99, "duration_seconds": 6.2, "processing_time_seconds": 1.8 }`
- **`error`**: `{ "type": "error", "session_id": "...", "error_code": "...", "detail": "..." }`

#### Browser Requirements & CPU Performance Notes
- **Microphone permissions**: Browsers require a secure context (`https://` or `http://localhost`) and explicit microphone permission granted by the user.
- **CPU latency**: Using `small` (`int8` on CPU), each rolling inference pass typically takes ~1–4 seconds depending on CPU load and window length. Concurrent sessions (`WS_MAX_CONCURRENT_SESSIONS=2`) and concurrent model inferences (`WHISPER_MAX_CONCURRENT_INFERENCES=1`) are bounded to protect system RAM and CPU.

### Error Handling
- Missing records return `404` (`{"detail": "...", "error_code": "not_found", "status_code": 404}`).
- Invalid payloads or silent/no-speech audio return `422` (`validation_error` / `no_speech_detected`).
- Empty or corrupt audio returns `400` (`invalid_audio`), unsupported media/extensions return `415` (`unsupported_audio_format`), and oversized uploads return `413` (`audio_too_large`).
- Unreachable database connections or failed model loading return sanitized `503` responses without exposing credentials or internal exceptions.

---

## Running Automated Tests

Automated backend tests run against isolated temporary SQLite databases created per test via Alembic migrations, so local user data is never modified.

From `backend/` with `.venv` activated:

```powershell
pytest -v
```

Frontend typecheck and build verification from `frontend/`:

```powershell
npm run typecheck

# Local preview/testing build (works when .env points VITE_API_BASE_URL to localhost)
npm run build -- --mode preview

# Production build check (must set a non-localhost URL, or "" for same-origin proxy)
$env:VITE_API_BASE_URL="https://api.your-backend-domain.com"
npm run build
```

---

## Production Deployment Guide

> **Note:** SpeechFlow AI runs `faster-whisper` (CPU `int8`) and stateful WebSockets (`/api/transcriptions/ws`), so the backend must be hosted on a stateful Docker container/VM platform rather than serverless functions.

### Recommended Deployment Architecture

1. **Frontend (`frontend/`)** → **Vercel Hobby** (or Netlify / Cloudflare Pages) over **HTTPS**:
   - Vercel SPA rewrite rules are configured in [frontend/vercel.json](frontend/vercel.json) so direct visits or reloads on `/history` and `/settings` resolve to `/index.html`.
   - Set Vercel **Root Directory** to `frontend`, **Framework Preset** to `Vite`, **Build Command** to `npm run build`, and **Output Directory** to `dist`.
2. **Backend (`backend/`)** → Docker container (`python:3.12-slim`) on **Render** (`Root Directory = backend`, `Dockerfile Path = ./Dockerfile`, `Health Check Path = /api/health`), **Railway**, **Fly.io**, or a VPS behind **Nginx / Caddy**:
   - [backend/Dockerfile](backend/Dockerfile) executes `alembic upgrade head` automatically before starting Uvicorn with **`--workers 1 --proxy-headers`**, ensuring database migrations apply even on free PaaS tiers (such as Render Free) where Pre-Deploy Commands and SSH are disabled.
   - Always keep **`--workers 1`** because `WhisperService` and `StreamingSessionManager` store model state and concurrent WebSocket session limits in process memory.
   - Terminate TLS upstream so browsers can access `navigator.mediaDevices` (`https://`) and upgrade to `wss://`.
3. **Database** → Managed **MySQL 8.x** or MySQL-compatible **TiDB Cloud Starter** (port `4000`, `utf8mb4_unicode_ci`, TLS enabled via `DB_SSL_CA=/etc/ssl/certs/ca-certificates.crt` bundled in the Debian image).

### Required Production Environment Variables

#### Backend Environment Variables
- `ENVIRONMENT=production`
- `DEBUG=false`
- `ENABLE_API_DOCS=false` *(automatically disabled when `ENVIRONMENT=production` unless explicitly set `true`)*
- `LOG_LEVEL=INFO`
- `CORS_ORIGINS=https://your-frontend-domain.vercel.app` *(exact HTTPS origin without trailing slash; strictly rejects missing/empty/wildcard/localhost origins on both CORS and WebSocket `/api/transcriptions/ws`)*
- `DATABASE_URL` **or** `DB_HOST`, `DB_PORT` (`3306` / `4000` for TiDB), `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- **Managed MySQL / TiDB TLS Settings**:
  - `DB_SSL_CA=/etc/ssl/certs/ca-certificates.crt`
  - `DB_SSL_VERIFY_CERT=true`
  - `DB_SSL_VERIFY_IDENTITY=true`
- **Whisper Settings**:
  - `WHISPER_MODEL_SIZE=small` on `2+ GB RAM` servers, or **`WHISPER_MODEL_SIZE=tiny`** on `512 MB RAM` free containers (e.g. Render Free)
  - `WHISPER_DEVICE=cpu`
  - `WHISPER_COMPUTE_TYPE=int8`
  - `WHISPER_CPU_THREADS=4` (set `1` on constrained `0.1 vCPU` free containers)
  - `WHISPER_PRELOAD=true`
  - `WHISPER_LOCAL_FILES_ONLY=true` *(baked into `backend/Dockerfile` alongside `HF_HUB_OFFLINE=1` when `PRELOAD_WHISPER_MODEL=true`)*
  - `WHISPER_MAX_CONCURRENT_INFERENCES=1`
  - `WS_MAX_CONCURRENT_SESSIONS=1` *(recommended on `512 MB` instances; default `2`)*

#### Frontend Build-Time Environment Variable
- `VITE_API_BASE_URL=https://api.your-backend-domain.com`
  - Production builds (`npm run build`) require `VITE_API_BASE_URL` at build time and **fail fast** (even outside CI/Vercel) if `VITE_API_BASE_URL` is unset or points to localhost (`localhost`, `127.0.0.1`, `0.0.0.0`, or `[::1]`). Pass `--mode preview` only if you intentionally need a local preview build against localhost, while `npm run dev` remains untouched for local development.
  - Leave `VITE_API_BASE_URL=""` (explicitly empty string) only if frontend and backend share the exact same domain behind a reverse proxy.

### Whisper Model Caching & Memory Footprint
- `Systran/faster-whisper-small` occupies **~464 MB** on disk and **~372 MB** resident RAM (**~704 MB peak working set** during load on `cpu` + `int8`), requiring `2+ GB RAM` in production.
- `Systran/faster-whisper-tiny` occupies **~75 MB** on disk and **~203 MB** resident RAM (**~291 MB peak working set** with FastAPI), fitting `512 MB` free containers when paired with `WHISPER_CPU_THREADS=1` and `WS_MAX_CONCURRENT_SESSIONS=1`.
- [backend/Dockerfile](backend/Dockerfile) pre-caches the CTranslate2 model snapshot into `/app/.cache/huggingface` (`HF_HOME`) during `docker build` via `faster_whisper.download_model` (`PRELOAD_WHISPER_MODEL=true`), then sets `HF_HUB_OFFLINE=1` and `WHISPER_LOCAL_FILES_ONLY=true` so container startup never hits Hugging Face Hub unexpectedly.
- **Important:** Changing `WHISPER_MODEL_SIZE` in this offline-cached production configuration requires **rebuilding the Docker image** with `--build-arg WHISPER_MODEL_SIZE=<new_size>` (on Render, setting `WHISPER_MODEL_SIZE=tiny` in Environment Variables automatically overrides the Docker `ARG` during build).

### Docker Build & Local Container Verification

Build the production backend image from the repository root:

```powershell
docker build -t speechflow-ai-backend ./backend
```

Start the single-worker FastAPI service cleanly (the container `CMD` automatically runs `alembic upgrade head` before starting Uvicorn on `${PORT:-8000}`):

```powershell
docker run -d --name speechflow-backend --env-file .env -p 8000:8000 speechflow-ai-backend
```

Or run Uvicorn directly in a production Linux VM environment (from `backend/`):

```bash
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips="*"
```

### WebSocket Proxy Timeout Requirements
- WebSocket sessions support up to `WS_MAX_SESSION_DURATION_SECONDS=300` (5 minutes).
- Reverse proxies (Nginx, Caddy, Cloudflare, PaaS load balancers) must support HTTP `101 Switching Protocols` upgrades and configure WebSocket read/idle timeouts **`>= 360s`**:

```nginx
location /api/transcriptions/ws {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 360s;
    proxy_send_timeout 360s;
}
```
