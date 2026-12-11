# PSYNERGY AI

Multi-Agent Psychological Support and Wellness Platform (Academic Prototype).

> **Academic & Non-Clinical Disclaimer**: PSYNERGY AI is a multi-agent wellness support prototype developed for academic demonstration. It is **not** a clinical diagnostic tool, does **not** prescribe medication, does **not** provide clinically validated risk predictions, and does **not** contact emergency services on your behalf.

## 1. Integrated Architecture

The four team implementations are integrated on branch `integration/psynergy` into one unified FastAPI + LangGraph + PostgreSQL (`pgvector`) + React platform. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for system diagrams and [docs/FINAL_VERIFICATION.md](docs/FINAL_VERIFICATION.md) for integrated test evidence and host release steps.

All conversational turns execute through one central LangGraph `StateGraph` (`app.orchestration.graph.build_orchestration_graph`):

1. **Risk Detection Agent** (`app.intelligence.agents.risk_detection_agent` — Vedant): Screens every turn first and overrides standard processing on `high`, `urgent`, `unknown`, or failed safety checks to serve crisis helpline guidance (`988` / `findahelpline.com`).
2. **Emotional Support Agent** (`app.ai.agents.emotional_support_agent` — Atharva): Context-aware empathetic responses grounded in consented history and `pgvector` RAG retrieval.
3. **Therapy & Intervention Agent** (`app.ai.agents.intervention_agent` — Atharva): Non-clinical CBT-inspired reflection, guided breathing, grounding (`5-4-3-2-1`), mindfulness, and stress management exercises.
4. **Voice Interaction Agent** (`app.ai.agents.voice_interaction_agent` — Atharva): Consent-gated `Faster-Whisper` speech-to-text transcription routed into the same central orchestration pipeline.
5. **Assessment Agent** (`app.intelligence.agents.assessment_agent` — Vedant): Non-diagnostic PHQ-9 and GAD-7 screening scoring, item-level support flagging, and history tracking.
6. **Behavioural Analysis Agent** (`app.intelligence.agents.behavioural_analysis_agent` — Vedant): Historical mood, stress, sleep, and journal trend insights.
7. **Personalisation Agent** (`app.intelligence.agents.personalisation_agent` — Vedant): Preference- and feedback-weighted wellness recommendations and check-in adaptation.

## 2. Team Roles & Contributions

| Member | Feature Branch | Integrated Scope |
| --- | --- | --- |
| Heet Kakaria | `feat/heet-core` | Core FastAPI backend, PostgreSQL + `pgvector` schema (13 tables), Alembic migrations, JWT/Argon2 auth, consent boundaries, LangGraph orchestration, Docker & integration |
| Amulya | `feat/amulya-fullstack` | 12-route React + TypeScript + Vite + Tailwind + Recharts frontend (`frontend/`), `app.interaction`, Mood/Journal/Dashboard APIs |
| Atharva | `feat/atharva-ai` | `app.ai` LLM abstraction, RAG ingestion/retrieval, Faster-Whisper STT, `backend/resources/` corpus, Emotional Support/Intervention/Voice agents, Voice & Interventions APIs |
| Vedant | `feat/vedant-intelligence` | `app.intelligence` PHQ-9/GAD-7 scoring, behavioural analytics, risk detection, personalisation agents, Assessments/Analytics/Recommendations/Check-ins APIs |

## 3. Technology Stack

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, Lucide React, Vitest
- **Backend**: Python 3.11.9, FastAPI, Pydantic v2, Pydantic Settings, SQLAlchemy 2.0, Alembic, PyJWT, `pwdlib[argon2]`, LangGraph, HTTPX, Pytest
- **Database**: PostgreSQL 16 + `pgvector` (`384`-dimensional cosine embeddings)
- **AI & Voice**: Ollama (`llama3.2:3b`), `sentence-transformers/all-MiniLM-L6-v2`, `faster-whisper` (`base`), NumPy, Pandas, Scikit-learn, PyAV

## 4. Environment Configuration

Copy `.env.example` to `.env` and set local development credentials (`DATABASE_URL`, `SECRET_KEY`, `POSTGRES_*`, `LLM_MODEL=llama3.2:3b`):

```powershell
Copy-Item .env.example .env
```

Never commit `.env`, database credentials, JWT secrets, API keys, or virtual environments.

> **HuggingFace Local Cache Notes**: If downloading `all-MiniLM-L6-v2` stalls on XET transport in restricted environments, run with `$env:HF_HUB_DISABLE_XET = "1"`. Once cached locally, set `$env:HF_HUB_OFFLINE = "1"` for near-instant local model loading.

## 5. Running Locally (Windows Quick Start & Manual Steps)

Review [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for the full demonstration walkthrough.

### Quick Start (Windows PowerShell)

```powershell
.\scripts\start-local.ps1
```

### Manual Step-by-Step

1. **Start PostgreSQL (`pgvector/pgvector:pg16`)**:
   ```powershell
   docker compose up -d postgres
   ```
2. **Pull Ollama Model (host terminal)**:
   ```powershell
   ollama pull llama3.2:3b
   ollama list
   ```
3. **Run Migrations & Knowledge Ingestion**:
   ```powershell
   cd backend
   .\.venv311\Scripts\python.exe -m alembic upgrade head
   .\.venv311\Scripts\python.exe -m app.ai.ingestion
   ```
4. **Start Backend & Frontend**:
   ```powershell
   .\backend\.venv311\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   cd frontend; npm run dev -- --host 127.0.0.1
   ```

- **Frontend**: `http://localhost:5173`
- **Backend API**: `http://localhost:8000`
- **Swagger / OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Checks**: `GET /health` and `GET /api/v1/health`

## 6. Docker Compose Backend Rebuild (Host Terminal)

```powershell
docker compose build backend
docker compose up -d
```

## 7. Running Verification Suites

### Backend (Python 3.11)

```powershell
# All suites (set TEST_DATABASE_URL to run live PostgreSQL/pgvector tests)
.\backend\.venv311\Scripts\python.exe -m pytest backend\tests -v
```

Latest verified run on `integration/psynergy` (`TEST_DATABASE_URL` set, `HF_HUB_OFFLINE=1`): **122 passed, 0 failed, 1 skipped** (`test_live_ollama_and_e2e_rag_generation` skipped pending host `ollama pull llama3.2:3b`).

### Frontend (`frontend/`)

```powershell
cd frontend
npm ci
npm run lint
npm run test
npm run build
```

Latest verified run: `tsc --noEmit` passed, `vitest run` passed (`3` files, `11` tests), `vite build` passed.

## 8. Privacy & Consent Guarantees

- All optional permissions (`memory_enabled`, `journal_analysis_enabled`, `external_ai_consent`, `voice_processing_consent`, `checkin_enabled`) default to `false`.
- Voice transcription (`POST /api/v1/voice/transcribe`) enforces `voice_processing_consent` (`403` when disabled).
- Disabling `memory_enabled` skips conversation persistence (`persisted: false`).
- Deleting an account (`DELETE /api/v1/users/me`) cascades deletion across personal tables while preserving shared `knowledge_documents` and `knowledge_embeddings`.
