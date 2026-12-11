# PSYNERGY AI

Multi-Agent Psychological Support and Wellness Platform (Academic Prototype).

> **Integration Status**: Core backend, database schema, Alembic migrations, authentication, consent enforcement, and central LangGraph orchestration are implemented on `feat/heet-core`. Teammate modules (`frontend/`, `app.ai`, `app.intelligence`, `app.interaction`) are awaiting controlled integration from their respective feature branches.

## 1. Seven-Agent Architecture

All conversational turns execute through a single central LangGraph `StateGraph` (`app.orchestration.graph.build_orchestration_graph`):

1. **Risk Detection Agent** (`app.intelligence.agents.risk_detection_agent` — Vedant): Screens every turn first and routes `high`, `urgent`, `unknown`, or failed safety checks to priority safety support before routine processing.
2. **Emotional Support Agent** (`app.ai.agents.emotional_support_agent` — Atharva): Empathetic, context-aware conversational support with RAG retrieval.
3. **Assessment Agent** (`app.intelligence.agents.assessment_agent` — Vedant): PHQ-9 and GAD-7 non-diagnostic screening questionnaires.
4. **Behavioural Analysis Agent** (`app.intelligence.agents.behavioural_analysis_agent` — Vedant): Historical mood, sleep, stress, and journal pattern insights.
5. **Voice Interaction Agent** (`app.ai.agents.voice_interaction_agent` — Atharva): Speech-to-text transcription routed into the same central chat pipeline.
6. **Therapy & Intervention Agent** (`app.ai.agents.intervention_agent` — Atharva): CBT-inspired reflection, breathing, grounding, and mindfulness exercises.
7. **Personalisation Agent** (`app.intelligence.agents.personalisation_agent` — Vedant): Adapts wellness recommendations and check-ins based on consented preferences and feedback.

## 2. Team Roles & Branches

| Member | Branch | Ownership |
| --- | --- | --- |
| Heet Kakaria | `feat/heet-core` | Core FastAPI backend, PostgreSQL + pgvector models, Alembic migrations, Auth/Users/Chat APIs, LangGraph orchestration, Docker & integration |
| Amulya | `feat/amulya-fullstack` | React + TypeScript frontend (`frontend/`), `app.interaction`, Mood/Journal/Dashboard APIs |
| Atharva | `feat/atharva-ai` | `app.ai` (LLM provider abstraction, RAG, Emotional Support, Intervention, Voice agents), Voice/Interventions APIs, `backend/resources/` |
| Vedant | `feat/vedant-intelligence` | `app.intelligence` (Assessment, Behavioural Analysis, Risk Detection, Personalisation agents), Assessments/Analytics/Recommendations/Check-ins APIs |

## 3. Technology Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, Pydantic Settings, SQLAlchemy 2.0, Alembic, PyJWT, Argon2 (`pwdlib[argon2]`), LangGraph, HTTPX
- **Database**: PostgreSQL 16 + `pgvector` (384-dimensional embeddings for `sentence-transformers/all-MiniLM-L6-v2`)
- **Frontend (pending branch merge)**: React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, Lucide React
- **Infrastructure & Testing**: Docker, Docker Compose, Pytest

## 4. Environment Configuration

Copy `.env.example` to `.env` and fill in environment values before running locally or with Docker:

```bash
cp .env.example .env
```

Never commit `.env`, real `SECRET_KEY` values, database credentials, or LLM API keys.

## 5. Local Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Run Alembic database migrations (requires PostgreSQL with `pgvector` configured in `DATABASE_URL`):

```bash
cd backend
alembic upgrade head
```

Start the FastAPI development server:

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- **Backend URL**: `http://localhost:8000`
- **Swagger / OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Checks**: `GET /health` and `GET /api/v1/health`

## 6. Docker Compose Setup

Start PostgreSQL (`pgvector/pgvector:pg16`) and the FastAPI backend:

```bash
docker compose up --build
```

Optionally start the local Ollama container alongside the stack:

```bash
docker compose --profile llm up --build
```

## 7. Running Tests

Execute the core backend integration and orchestration test suite:

```bash
python -m pytest backend/tests/integration -v
```

To run PostgreSQL + `pgvector` live database tests, set `TEST_DATABASE_URL` to a running PostgreSQL instance with `pgvector` installed. When `TEST_DATABASE_URL` is unset, live PostgreSQL tests are explicitly skipped while SQLite-backed unit/API/Alembic tests execute against isolated in-memory/temporary databases.

## 8. Privacy, Safety & Academic Disclaimer

- Optional permissions (`memory_enabled`, `journal_analysis_enabled`, `external_ai_consent`, `voice_processing_consent`, `checkin_enabled`) default to `false` and are enforced at backend service boundaries.
- Deleting a user account (`DELETE /api/v1/users/me`) cascades deletion to personal records while preserving shared `knowledge_documents` and `knowledge_embeddings`.
- **Disclaimer**: PSYNERGY AI is an academic wellness support prototype, not a clinically validated mental healthcare product. It does not diagnose mental illnesses, prescribe medication, claim clinically validated risk predictions, or replace qualified human care.
