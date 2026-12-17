# PlacementDNA

A college-specific placement intelligence platform. Seniors—and juniors who have attended an interview—share structured interview experiences via text or voice; juniors explore verified company insights and generate cited preparation plans.

---

## 1. Architecture Overview

```text
React + Vite + Tailwind CSS (Matte Dark/Light UI)
        │  HTTP (/api proxy -> http://127.0.0.1:8000)
        ▼
FastAPI (backend/main.py) — Auth, RBAC, Validation, Lifespan
        │
        ├── Deterministic Layer (SQLAlchemy 2.0 ORM + SQLite FTS5)
        │     └── data/app.db (users, companies, experiences, rounds, plans, flags, FTS5)
        │
        └── AI Layer (LangGraph)
              ├── Graph A: Experience Contribution (Extraction -> Intake -> Parallel Checks -> Quality)
              ├── Graph B: Preparation Planning (Parallel SQL/FTS5 -> Prep Agent -> Validate/Repair)
              └── data/checkpoints.db (SqliteSaver thread state)
```

### Key Design Decisions
- **Three-Layer Separation:** `main.py` (routes) → `graphs.py` / `agents.py` (AI orchestration) → `db.py` / `models.py` (SQLAlchemy 2.0 ORM + SQLite FTS5).
- **No Unnecessary AI:** Browsing companies, counting topic frequencies, toggling checklist tasks, and auth run deterministically in SQL without LLM calls.
- **No Vector DB or Supervisors:** SQLite FTS5 handles duplicate detection and evidence retrieval; LangGraph orchestrates 3 read-only tool-using agent roles as plain graph nodes.
- **Groq OpenAI-Compatible Client:** Configured via `GROQ_API_KEY` and `https://api.groq.com/openai/v1` (`openai/gpt-oss-120b` for chat/structured output, `whisper-large-v3-turbo` for speech-to-text).

---

## 2. Role-Driven Workflows

| Role | Access & Capabilities |
| :--- | :--- |
| **Participant (`junior`)** | Default workspace: **Explore** company archive, view **Company Intelligence** (topic frequencies, round breakdowns, supporting excerpts), and build/track **My Preparation** checklists. |
| **Contributor (`senior`, or `junior` after unlocking)** | Full access to **Contribute** (5-question text/voice form, AI extraction, follow-up resume, editable preview, idempotent publish) and **My Contributions** (edit summary/advice or withdraw reports). |
| **Junior Upgrade Path** | Juniors cannot contribute until they confirm they have attended an interview via `POST /auth/unlock-contributor` (or the **Share Interview** prompt in the UI). |

---

## 3. Backend Module Reference (`backend/`)

| File | Responsibility |
| :--- | :--- |
| `config.py` | Loads `GROQ_API_KEY`, OAuth credentials, and SQLite paths from `.env`. |
| `models.py` | SQLAlchemy 2.0 ORM models (`User`, `Company`, `Experience`, `Round`, `Plan`, `PlanTask`, `Flag`, `Bookmark`). |
| `db.py` | Database initialization (with `ALTER TABLE` migration for OAuth/RBAC columns), ORM CRUD, atomic idempotent publishing, withdrawal cascading, and SQLite FTS5 search. |
| `schemas.py` | Explicit Pydantic v2 contracts (`ExperienceDraft`, `QualityReport`, `PrepPlan`, `CompanyIntelligence`, etc.). |
| `auth.py` | PBKDF2-HMAC-SHA256 password hashing and HMAC-SHA256 bearer tokens. |
| `oauth.py` | Google and GitHub OAuth 2.0 authorization & code exchange via `httpx`. |
| `state.py` | LangGraph `TypedDict` states (`ContributionState`, `PreparationState`) with `operator.add` reducers for parallel branches. |
| `tools.py` | Read-only `@tool` functions scoped to Agent 1 (Intake), Agent 2 (Evidence & Quality), and Agent 3 (Preparation). |
| `agents.py` | Source-grounded extraction node, bounded tool-calling loops, and plan repair node. |
| `graphs.py` | Compiles Graph A (with `SqliteSaver` checkpointer) and Graph B (with citation & daily budget validator + fallback). |
| `transcription.py` | Speech-to-text adapter with guaranteed temporary audio file cleanup. |
| `main.py` | FastAPI app, `lifespan` setup, RBAC guards, and all REST endpoints. |

---

## 4. API Endpoints

- **Health & Auth:** `GET /health`, `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/unlock-contributor`, `GET /auth/oauth/{provider}/start`, `GET /auth/oauth/{provider}/callback`
- **Contribution (Contributor RBAC):** `POST /experiences/transcribe`, `POST /experiences/draft`, `POST /experiences/publish`, `GET /experiences/mine`, `PATCH /experiences/{id}`, `DELETE /experiences/{id}`
- **Explore & Flagging:** `GET /companies`, `GET /companies/{id}/intelligence`, `POST /experiences/{id}/flag`
- **Preparation Plans:** `POST /plans`, `GET /plans/{id}`, `PATCH /plans/{id}/tasks/{task_id}`

---

## 5. Local Setup & Running

### 1. Configure Environment
Copy `backend/.env.example` to `backend/.env` and set:
- `GROQ_API_KEY` (required for LLM extraction, agents, and Whisper transcription)
- Optional OAuth credentials: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`
  - Google redirect URI: `http://localhost:8000/auth/oauth/google/callback`
  - GitHub callback URL: `http://localhost:8000/auth/oauth/github/callback`

### 2. Run Backend
```fish
cd backend
source .venv/bin/activate.fish
uvicorn main:app --reload --port 8000
```

### 3. Run Frontend
```fish
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### 4. Run Tests
```fish
backend/.venv/bin/pytest backend/tests -v
```
Tests use a deterministic `FakeLLM`, fake transcriber, and mocked OAuth exchange so the entire suite runs offline.
