# PSYNERGY AI — Integrated Architecture

> **Academic Prototype Disclaimer**: PSYNERGY AI is an academic multi-agent psychological support and wellness prototype. It is **not** a clinical diagnostic system, does **not** prescribe medication, does **not** claim clinically validated risk predictions, and does **not** contact emergency services on the user's behalf.

## 1. System Overview

PSYNERGY AI integrates four domain layers into a single full-stack application:

- **Core & Orchestration (`feat/heet-core`)**: FastAPI (`backend/app/main.py`), configuration & safety exceptions (`backend/app/core/`), Pydantic & `AgentState` contracts (`backend/app/contracts/`), PostgreSQL + `pgvector` SQLAlchemy models (`backend/app/database/`), Alembic (`backend/alembic/`), Auth/Users/Chat routers (`backend/app/api/{auth,users,chat}.py`), and the central LangGraph workflow (`backend/app/orchestration/`).
- **Generative AI, RAG & Voice (`feat/atharva-ai`)**: LLM provider abstraction (`OllamaProvider`, optional `ExternalLLMProvider`), knowledge base (`backend/resources/knowledge/`), chunking & ingestion (`app.ai.ingestion`), `sentence-transformers/all-MiniLM-L6-v2` embeddings (`384`-d), `pgvector` retrieval (`app.ai.retrieval`), Faster-Whisper speech-to-text (`app.ai.voice`), Voice & Interventions APIs (`backend/app/api/{voice,interventions}.py`), and three specialised agents (`emotional_support_agent`, `intervention_agent`, `voice_interaction_agent`).
- **Psychological Intelligence & Safety (`feat/vedant-intelligence`)**: Non-diagnostic PHQ-9 and GAD-7 scoring (`app.intelligence.assessments`), emotional & behavioural trend analytics (`app.intelligence.behaviour`), risk detection & priority safety routing (`app.intelligence.risk`), preference-weighted personalisation (`app.intelligence.personalisation`), Assessments/Analytics/Recommendations/Check-ins APIs, and four specialised agents (`risk_detection_agent`, `assessment_agent`, `behavioural_analysis_agent`, `personalisation_agent`).
- **Frontend & Interaction (`feat/amulya-fullstack`)**: React + TypeScript + Vite + Tailwind CSS + Recharts single-page application (`frontend/src/`) covering 12 routes, paired with mood, journal, and dashboard services (`backend/app/interaction/` and `backend/app/api/{mood,journal,dashboard}.py`).

## 2. Central LangGraph Multi-Agent Orchestration

All conversational turns execute through `build_orchestration_graph` in `backend/app/orchestration/graph.py` sharing canonical `AgentState` (`backend/app/contracts/agent.py`).

```mermaid
flowchart TD
    IN["User Chat Input (POST /api/v1/chat/message)"] --> VAL["validate_request"]
    VAL --> CTX["load_context (Consented History, Mood, Journal, Assessments)"]
    CTX --> RISK["risk_detection (Risk Detection Agent)"]
    RISK -->|"evaluate_safety_route: safety_support"| SAFE["safety_support_response (988 / findahelpline.com)"]
    RISK -->|"evaluate_safety_route: supportive_clarification"| CLAR["clarification_response"]
    RISK -->|"evaluate_safety_route: standard"| INT["intent_classification (classify_intent)"]
    INT --> SPEC["specialised_agents (select_specialised_agents)"]
    SPEC -->|"emotional_support / general_wellness"| ESA["emotional_support_agent + pgvector RAG"]
    SPEC -->|"intervention"| IA["intervention_agent (CBT, Breathing, Grounding)"]
    SPEC -->|"assessment"| AA["assessment_agent (PHQ-9 / GAD-7)"]
    SPEC -->|"behavioural_insight"| BAA["behavioural_analysis_agent"]
    SPEC -->|"voice_input"| VIA["voice_interaction_agent -> emotional_support_agent"]
    ESA --> PERS["personalisation (personalisation_agent)"]
    IA --> PERS
    AA --> PERS
    BAA --> PERS
    VIA --> PERS
    PERS --> ASM["response_assembly"]
    ASM --> FSV["final_safety_validation (Prohibited Phrase Guard)"]
    SAFE --> FSV
    CLAR --> FSV
    FSV --> OUT["Structured ChatResponse + Conditional DB Persistence"]
```

### Priority Safety Guarantees

1. `risk_detection` runs unconditionally on every turn before intent routing or conversational generation.
2. When `requires_support` is `True`, `risk_level` is `high`/`urgent`/`unknown`, or `risk_detection` fails (`evaluate_safety_route` returns `"safety_support"`), standard agents, RAG generation, and routine recommendations are bypassed.
3. `final_safety_validation` (`validate_final_response` in `backend/app/orchestration/safety.py`) filters prohibited diagnostic, prescription, emergency-action fabrication, or cure-guarantee phrasing before responses are returned or saved.

## 3. PostgreSQL + pgvector Relational Schema

Alembic revision `20261211_0001` (`backend/alembic/versions/20261211_0001_initial_schema.py`) provisions the `vector` extension and 13 tables:

```mermaid
erDiagram
    users ||--|| user_preferences : "1:1 (CASCADE)"
    users ||--o{ conversation_sessions : "1:N (CASCADE)"
    users ||--o{ conversation_messages : "1:N (CASCADE)"
    conversation_sessions ||--o{ conversation_messages : "1:N (CASCADE)"
    users ||--o{ mood_entries : "1:N (CASCADE)"
    users ||--o{ journal_entries : "1:N (CASCADE)"
    users ||--o{ assessment_results : "1:N (CASCADE)"
    users ||--o{ behavioural_insights : "1:N (CASCADE)"
    users ||--o{ intervention_records : "1:N (CASCADE)"
    users ||--o{ recommendations : "1:N (CASCADE)"
    users ||--o{ checkins : "1:N (CASCADE)"
    knowledge_documents ||--o{ knowledge_embeddings : "1:N (VECTOR 384)"
```

- Shared corpus tables (`knowledge_documents`, `knowledge_embeddings`) have no user foreign key so account deletion (`DELETE /api/v1/users/me`) cascades strictly to personal records while preserving the wellness knowledge base.

## 4. Retrieval-Augmented Generation (RAG) Pipeline

```mermaid
flowchart LR
    FILES["backend/resources/knowledge/*.md|txt|json"] --> ING["app.ai.ingestion (Deterministic UUIDv5 + SHA-256 Hash)"]
    ING --> CHUNK["chunk_text (240 words, 40-word overlap)"]
    CHUNK --> EMB["all-MiniLM-L6-v2 (384-d L2-normalised vectors)"]
    EMB --> PG["PostgreSQL knowledge_documents & knowledge_embeddings (pgvector)"]
    QUERY["User Chat Message"] --> QEMB["Embed Query (384-d)"]
    QEMB --> RET["Cosine Similarity Search (top_k=5, threshold>=0.25)"]
    PG --> RET
    RET --> LLM["OllamaProvider (llama3.2:3b) / Safe Template Fallback"]
```

## 5. Authentication, Consent Enforcement & Security Flow

```mermaid
sequenceDiagram
    participant U as React Frontend (In-Memory Token)
    participant A as FastAPI /api/v1
    participant D as PostgreSQL (users & user_preferences)
    U->>A: POST /auth/register or /auth/login
    A->>D: Verify Argon2 password hash & fetch user
    A-->>U: JWT Bearer Token (HS256)
    U->>A: POST /voice/transcribe (or /chat/message, /dashboard)
    A->>A: get_current_user (JWT decode + active check)
    A->>D: Load ConsentSnapshot (all optional flags default false)
    alt Consent disabled (e.g. voice_processing_consent=false)
        A-->>U: 403 Forbidden (Explicit consent error)
    else Consent enabled & memory_enabled checked
        A->>D: Execute consented operation (no history written if memory_enabled=false)
        A-->>U: Authorised JSON response
    end
```

- JWT access tokens in the React client (`frontend/src/services/apiClient.ts`) are held in memory rather than `localStorage` to avoid XSS token persistence.

## 6. Deployment & Runtime Topology

```mermaid
flowchart LR
    HOST_FE["Vite Frontend (http://localhost:5173)"] -->|"HTTPS/HTTP + CORS + Bearer JWT"| BACK["FastAPI + Uvicorn (http://localhost:8000)"]
    BACK -->|"postgresql+psycopg (127.0.0.1:5432)"| PG["Docker: psynergy-postgres (pgvector/pgvector:pg16)"]
    BACK -->|"HTTP API (127.0.0.1:11434 or host.docker.internal:11434)"| OLL["Ollama Runtime (llama3.2:3b)"]
    BACK -->|"Local CPU Cache (all-MiniLM-L6-v2 & Faster-Whisper base)"| MODELS["Local HuggingFace / CTranslate2 Models"]
```
