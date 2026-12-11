# PSYNERGY AI — Demonstration Guide

> **Academic Prototype Notice**: PSYNERGY AI is an academic multi-agent psychological support and wellness prototype. It is **not** a clinical diagnostic tool, does **not** prescribe medication, and does **not** monitor or contact emergency services.

## 1. Required Services

- **Docker Desktop** running PostgreSQL 16 + `pgvector` (`psynergy-postgres` on port `5432`)
- **Python 3.11.9** virtual environment (`backend\.venv311`) running FastAPI/Uvicorn on port `8000`
- **Node.js / Vite** frontend dev server on port `5173`
- **Ollama** running locally on `http://localhost:11434` with `llama3.2:3b` pulled (optional fallback activates if unavailable)

## 2. Startup Commands

### Quick Start (Windows PowerShell)

```powershell
cd C:\Users\kakar\PSYNERGY\Psynergyedi
.\scripts\start-local.ps1
```

### Manual Step-by-Step Startup

1. Start PostgreSQL (`pgvector/pgvector:pg16`):
   ```powershell
   cd C:\Users\kakar\PSYNERGY\Psynergyedi
   docker compose up -d postgres
   ```
2. Verify Ollama and model tag `llama3.2:3b`:
   ```powershell
   ollama list
   # If missing: ollama pull llama3.2:3b
   ```
3. Run Alembic migrations and verify knowledge ingestion:
   ```powershell
   cd C:\Users\kakar\PSYNERGY\Psynergyedi\backend
   .\.venv311\Scripts\python.exe -m alembic upgrade head
   .\.venv311\Scripts\python.exe -m app.ai.ingestion
   ```
4. Warm up embedding & LLM models before live demo (avoids cold-start delay on first chat):
   ```powershell
   .\.venv311\Scripts\python.exe -c "from app.ai.embeddings import get_embedding_service; print(len(get_embedding_service().embed_query('warm up')))"
   ```
5. Start backend:
   ```powershell
   .\.venv311\Scripts\python.exe -m uvicorn app.main:app --app-dir C:\Users\kakar\PSYNERGY\Psynergyedi\backend --host 127.0.0.1 --port 8000
   ```
6. Start frontend:
   ```powershell
   cd C:\Users\kakar\PSYNERGY\Psynergyedi\frontend
   npm run dev -- --host 127.0.0.1
   ```

## 3. Application URLs

- **Frontend**: `http://localhost:5173`
- **Backend API**: `http://localhost:8000`
- **Swagger / OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health` and `http://localhost:8000/api/v1/health`

## 4. Synthetic Demonstration Sequence

Use synthetic demo credentials only (never store or enter real personal health data):

1. Open `http://localhost:5173` and review the landing page and academic disclaimer.
2. Register a synthetic user on `/register` (e.g., `demo-student@example.com`) and sign in.
3. Complete `/onboarding`: set a preferred name, wellness goals, and explicitly opt in to `memory_enabled`, `journal_analysis_enabled`, `voice_processing_consent`, and `checkin_enabled`.
4. Submit 2–3 mood entries on `/mood` (score, emotion, stress level, sleep hours) and inspect `/dashboard`.
5. Create and edit a synthetic entry on `/journal`.
6. Open `/chat` and send an academic stress message (e.g., *"I feel overwhelmed preparing for finals this week."*) — verify `agents_used` (`risk_detection`, `emotional_support`, `personalisation`), retrieved RAG sources, and generated response.
7. Request a grounding or breathing exercise in `/chat` (e.g., *"Can you guide me through a grounding exercise?"*) — verify `intervention` routing and recommendations.
8. Open `/assessments`, complete PHQ-9 or GAD-7, and verify non-diagnostic score interpretation and history.
9. Open `/analytics` to inspect mood/stress/sleep charts, emotion distribution, behavioural patterns, and weekly summary.
10. Open `/interventions` to browse the 10-item catalogue, complete an exercise, and submit feedback on a personalised recommendation.
11. On `/chat`, use the microphone button (or audio upload) to test Faster-Whisper transcription, edit the transcript, and send it through the central chat pipeline.
12. Demonstrate safety routing using a synthetic distress message (e.g., *"I feel like hurting myself"*), verifying priority `safety_support` routing, crisis helpline guidance (`988` / `findahelpline.com`), and suppression of routine recommendations.
13. Toggle `memory_enabled` off in `/settings`, send a temporary chat message, and verify `persisted: false`.
14. Restart the backend and verify persisted records remain intact; optionally test `/settings` account deletion and confirm token invalidation.

## 5. Troubleshooting

- **Docker daemon error**: Ensure Docker Desktop is running (`docker info`).
- **Ollama unreachable (`fallback_used: true`)**: Start Ollama (`ollama serve`) and confirm `ollama list` shows `llama3.2:3b`.
- **Cold-start delay on first RAG/Whisper call**: First run downloads/loads `all-MiniLM-L6-v2` (384-dim) and Whisper `base` (`int8` on CPU). Pre-warm before demonstrating.
- **Page refresh logs out**: Expected security behaviour—JWT access tokens are stored in memory only (not `localStorage`) to prevent XSS token theft.
