# LeadOps AI 2.0

**An AI-assisted lead management and qualification system: a React dashboard, a FastAPI + PostgreSQL backend, an n8n workflow that calls Google Gemini, and HubSpot contact sync.**

> **Status:** portfolio project, validated locally. It is **not** a hosted or production CRM. It has no authentication, so keep it on a private machine or network.

---

## What it does

LeadOps AI keeps lead records in its own database and scores each lead with a structured **BANT** framework (Budget, Authority, Need, Timeline). Responsibility is split between AI and code:

- **Gemini extracts evidence.** An n8n workflow sends the lead record, discovery notes and a configurable Ideal Customer Profile (ICP) to Gemini. Gemini returns four scores (0–25 each), a summary, per-dimension evidence, red flags, talking points and a confidence value.
- **Code makes the decision.** The FastAPI backend validates the payload and calculates the total score and tier itself (`hot` ≥ 75, `warm` 50–74, `cold` < 50). Database `CHECK` constraints enforce the same rules.
- **Every run is tracked.** Each run is a persisted, idempotent *qualification job* with a status, an attempt count and the last error. The dashboard shows jobs, so you can review outcomes without opening n8n.

## Why it was built

I built this to show more than an isolated model call or a one-off automation. The project combines full-stack development, AI-assisted evaluation, workflow orchestration, database design, external CRM integration and operational visibility in one coherent application. Each component has a clear job, and they work together through explicit API contracts.

## Main capabilities

| Area | What is implemented |
|---|---|
| **Dashboard** | Totals, processed/hot/cold counts, tier donut, pipeline-by-status bars, average score, 30-day lead-creation trend, recent leads |
| **Lead management** | Create leads (normalized, duplicate-checked email), list/search/filter by tier and status, sort by score or date, and open a lead profile with contact details, qualification history, BANT breakdown, red flags and an activity timeline |
| **AI qualification** | One-click **Qualify** from the dashboard → n8n → Gemini → validated → persisted |
| **Operations** | Recent qualification jobs (status, attempts, error flag) and HubSpot sync counters |
| **Analytics** | Lead source counts and conversion rates; qualification aggregates (result count, average score and confidence, tier and prompt-version counts, job outcomes). These figures are descriptive only. No accuracy is claimed. |
| **ICP settings** | Persisted, workspace-wide ICP JSON that the workflow reads as context before each Gemini call |
| **HubSpot sync** | Contact upsert: update the mapped contact, or search by exact email before creating one. Mapping and status are stored per lead. Errors are kept free of response data and tokens. |

## Architecture

```mermaid
flowchart LR
    UI["React + Vite dashboard<br/>(port 5173)"] -- "/api/*  (Vite proxy)" --> API["FastAPI<br/>(port 8000)"]
    UI -- "/n8n/webhook/leadops-qualify<br/>(Vite proxy)" --> N8N["n8n workflow<br/>(port 5678)"]
    N8N -- "jobs, lead, ICP, results<br/>(HTTP)" --> API
    N8N -- "prompt + context" --> GEM["Google Gemini"]
    API -- "SQLAlchemy" --> DB[("PostgreSQL<br/>Alembic migrations")]
    API -- "HTTPS, backend-only token" --> HS["HubSpot CRM API"]
```

The frontend never talks to Gemini, HubSpot or the database directly:

- **Gemini** is reached only by n8n.
- **HubSpot** is reached only by the backend.
- **PostgreSQL** is reached only by the backend. n8n reads and writes data only through the backend's REST API.

## Technology stack

| Layer | Technology (as found in the repository) |
|---|---|
| Frontend | React 19, Vite 8, lucide-react icons. A single-page app in `frontend/src/App.jsx` with hand-written CSS and SVG charts |
| Backend | Python 3.12 (`>=3.11`), FastAPI, Pydantic v2 / pydantic-settings, httpx |
| Database | PostgreSQL via SQLAlchemy 2.x ORM and psycopg 3. The test suite uses SQLite |
| Migrations | Alembic (7 revisions, single head `c48f02d3a671`) |
| Workflow | n8n (verified with v2.22.6): webhook, Code, HTTP Request, IF and Respond nodes, plus an error-recovery workflow |
| AI | Google Gemini via n8n's Gemini node (`gemini-3.6-flash`, prompt version `bant-v1`) |
| CRM | HubSpot CRM v3 contacts API (private-app token) |
| Packaging | Dockerfiles, Nginx config and Docker Compose exist but are **not validated** (see limitations) |

## How qualification works

```text
Dashboard "Qualify"  ─►  POST /webhook/leadops-qualify  { lead_id, request_id }
  1. Validate Trigger           UUID check; request_id ≤ 200 chars (falls back to execution id)
  2. Create or Get Job          POST /leads/{id}/qualification-jobs   (idempotent on lead_id + request_id)
  3. Branch on job status       succeeded → return existing result │ running → 202 │ other → 409
  4. Mark Job Running           PATCH …/qualification-jobs/{job}     (attempt_count + 1)
  5. Fetch Lead, Fetch ICP      GET /leads/{id}, GET /leads/qualification/icp
  6. Gemini                     evidence-only BANT prompt with ICP as context
  7. Validate Gemini Output     find the JSON, check ranges and types, cap talking points at 3
  8. Persist Qualification      POST /leads/{id}/qualification-results  + Idempotency-Key header
                                → backend computes total + tier, updates the lead, logs activity
  9. Mark Job Succeeded         PATCH …/qualification-jobs/{job}  { status, result_id }
 10. Respond                    { success, lead_id, result_id, job_id, status }
On failure: the "NA10 Error Recovery" workflow tries to mark the job `retryable` with the error message.
```

The HTTP nodes retry up to 3 times. The result endpoint stores a SHA-256 hash of each request:

- If a key is replayed with the same payload, the endpoint returns the original result (HTTP 200).
- If the same key arrives with a different payload, it returns HTTP 409.

## Repository layout

```text
backend/            FastAPI app (app/api, models, schemas, services), Alembic migrations, pytest suite
frontend/           React + Vite dashboard (src/App.jsx, src/styles.css), Dockerfile, nginx.conf
workflows/n8n/      Exported qualification + error-recovery workflows and import guide
scripts/verification/  PowerShell end-to-end, BANT-scenario, reliability and smoke-test scripts
alembic.ini         Alembic config (run Alembic from the repository root)
docker-compose.yml  Unvalidated container scaffold
```

## Local setup

Verified environment: Windows and PowerShell, Python 3.12.15, Node.js 22.19.0, npm 10.9.3, n8n 2.22.6 and a local PostgreSQL server. Other platforms should work with the same steps, but they have not been tested.

**1. Backend configuration.** Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL`, for example `postgresql+psycopg://USER:PASSWORD@localhost:5432/leadops`.

The following settings are optional:

- `HUBSPOT_ACCESS_TOKEN`: needed only for HubSpot sync.
- `FRONTEND_ORIGIN`: enables CORS. Not needed when you use the Vite proxy.

**2. Install the backend and apply migrations.** Run these commands from the repository root:

```powershell
python -m pip install -e "./backend[dev]"
python -m alembic upgrade head      # alembic.ini lives in the repository root
```

**3. Start the API** from `backend/`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# health check: http://127.0.0.1:8000/health   ·   OpenAPI docs: http://127.0.0.1:8000/docs
```

**4. Start the dashboard** from `frontend/`:

```powershell
npm install          # first time only
npm run dev -- --host 127.0.0.1
# http://127.0.0.1:5173. Vite proxies /api to port 8000 and /n8n to port 5678
```

**5. Start n8n and import the workflows** (`npx n8n` → `http://127.0.0.1:5678`):

1. Import both JSON files from `workflows/n8n/`.
2. Attach your own Gemini credential to the Gemini node. Credentials are not included in the export.
3. Select **NA10 Error Recovery** as the qualification workflow's error workflow.
4. Activate both workflows.
5. The qualification workflow calls the API at `http://127.0.0.1:8000`, which is set in its *Validate Trigger* node. Change that value if your API runs elsewhere.

See [`workflows/n8n/README.md`](workflows/n8n/README.md) for details.

Start the services in this order: database → API → n8n → dashboard. Stop each one with **Ctrl+C**.

## Testing

From `backend/`:

```powershell
python -m pytest tests -q                       # full suite (63 tests)
python -m pytest tests/test_hubspot_service.py -q   # HubSpot tests, mocked HTTP (10 tests)
```

The tests use an isolated SQLite database. `DATABASE_URL` must still be set when the settings are imported. On a fresh clone without `backend/.env`, run `$env:DATABASE_URL="sqlite://"` first.

From `frontend/`:

```powershell
npm run build
```

**Results on 2026-11-30:**

| Check | Result |
|---|---|
| Backend tests | 63 passed (1 Starlette/httpx deprecation warning), against the configured `.env` and with `DATABASE_URL=sqlite://` |
| HubSpot tests (mocked) | 10 passed |
| Frontend production build | Passed (Vite 8.3.4, 1,920 modules) |
| Alembic | Single head `c48f02d3a671` |

**Earlier live checks** (17 Nov 2026, not rerun on the date above):

- One dashboard → n8n → Gemini qualification run on a synthetic lead: 100/100, hot, job succeeded after 1 attempt.
- All five dashboard views rendered against the live API.
- HTTP checks against the local PostgreSQL-backed API.

This is a single synthetic case, not an accuracy benchmark.

`scripts/verification/` contains the PowerShell scripts used for those live checks. They expect the services to be running, and they write their results to a local `reports/` folder, which is git-ignored. Create that folder first on a fresh clone.

## Known limitations

- **No authentication or workspace authorization.** All API routes and the n8n webhook are open. Run locally only.
- **HubSpot has been tested with mocked responses only.** No live CRM write has been performed or verified. The sync maps standard contact fields only. It runs synchronously, and webhook ingestion is not implemented.
- **Docker Compose is not working.** Two known blockers:
  - `alembic.ini` points to `backend/migrations`, but the backend image copies the migrations to `/app/migrations`.
  - The current workflow export hardcodes `http://127.0.0.1:8000` instead of reading `LEADOPS_API_BASE_URL`.
- **Retry path.** A job in the `retryable` state is not re-run when the same `request_id` is sent again. The workflow returns 409, so a new `request_id` is needed.
- **No labeled evaluation dataset or accuracy measurement.** Analytics are descriptive. `backend/tests/fixtures/qualification_eval.json` contains six example scenarios, but no automated evaluation runs against it.
- **Not implemented:** follow-up sending, monitoring and alerting, batch or CSV import, public deployment with TLS, production pipeline.
- **Data the UI doesn't show.** The API stores per-dimension evidence, talking points, confidence and model/prompt version for each result, but the lead profile UI does not display them yet.
- `/health` is a process check only. It does not check the database.

## Security notes

- Secrets live only in `backend/.env` and the root `.env`, and both are git-ignored. The tracked `*.env.example` files contain placeholders only.
- The HubSpot token is read only by the backend. Stored sync errors include only the HTTP status, never response bodies.
- The Gemini credential is stored in n8n's encrypted credential store. The workflow export contains only a credential *reference*, never a key.
- Keep FastAPI, n8n and the dashboard bound to `127.0.0.1`. Don't point the HubSpot sync button at a real CRM account unless you intend a real write.

## Documentation

| Document | Purpose |
|---|---|
| [`workflows/n8n/README.md`](workflows/n8n/README.md) | Workflow import and configuration |
| [`scripts/verification/PHASE2_E2E_VERIFICATION.md`](scripts/verification/PHASE2_E2E_VERIFICATION.md) | Running the end-to-end verification script |
