# LeadOps AI 2.0 — Phase 2

Lead qualification demo using React/Vite, FastAPI, SQLAlchemy, PostgreSQL/Supabase, n8n, and Gemini.

## Phase 2 changes

- Canonical deterministic BANT scoring service: four integer component scores (0–25), total calculated by the API, Hot ≥75, Warm ≥50, otherwise Cold.
- Lead qualification notes are persisted in the database and can be created/edited through the lead API and supplied in the dashboard's Add Lead form.
- Qualification job records track request identity, state, attempts, errors, and linked results. Repeated creation requests with the same lead and request ID return the same job.
- n8n export reads saved `qualification_notes` from the lead record; it does not contain test-lead-specific hardcoded notes.
- Evaluation fixture set and automated tests cover score boundaries, invalid scores, notes persistence, and idempotent job creation.

## Local setup

1. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL`. Never commit `.env`.
2. From the repository root, activate your Python environment and install the backend: `pip install -e "./backend[dev]"`.
3. Apply migrations: `alembic -c alembic.ini upgrade head`.
4. Start FastAPI from `backend`: `uvicorn app.main:app --reload --port 8000`.
5. From `frontend`, run `npm install` then `npm run dev`.
6. Import `workflows/n8n/LeadOps AI - Lead Qualification (Gemini + FastAPI).json` into n8n. Configure Gemini credentials inside n8n, not in the exported workflow. Confirm `apiBaseUrl` in the workflow points to the API address reachable from the n8n process. The default is `http://127.0.0.1:8000` for local n8n.
7. Activate the workflow and use the production webhook path `/webhook/leadops-qualify` (test mode uses `/webhook-test/leadops-qualify`).

## API highlights

- `POST /api/v1/leads` — create a lead; optional `qualification_notes`.
- `PATCH /api/v1/leads/{lead_id}` — update lead fields and qualification notes.
- `POST /api/v1/leads/{lead_id}/qualification-results` — persist validated BANT components with `Idempotency-Key`.
- `POST /api/v1/leads/{lead_id}/qualification-jobs` — create or retrieve a job by `{ "request_id": "..." }`.
- `GET /api/v1/leads/{lead_id}/qualification-jobs` — list recent jobs.
- `PATCH /api/v1/leads/{lead_id}/qualification-jobs/{job_id}` — update orchestration state (`queued`, `running`, `retryable`, `succeeded`, `failed`).

A retry of the same logical qualification attempt must reuse the same request ID/idempotency key. A changed input must use a new request ID.

## Tests and evaluation

From `backend`, run `pytest -q`. Deterministic tests do not call Gemini. `tests/fixtures/qualification_eval.json` is the starter LLM evaluation dataset; run model evaluations separately against the configured provider and record the model/prompt version alongside results. Do not interpret a single model run as a deterministic assertion.

## Operational notes

- Database schema changes require `alembic upgrade head` before running the updated API.
- n8n credentials must be configured locally and are intentionally not included in the workflow export.
- Failure recovery is bounded; inspect the n8n execution and persisted job error when a run fails.
- Phase 2 does not include CRM synchronization, outbound messaging, multi-agent workflows, or production authentication/multi-tenancy.


## Phase 2 / NA10 orchestration

The `workflows/n8n/` folder contains the main qualification workflow and a separate error-recovery workflow. Import both, configure the FastAPI base URL and Gemini credential, activate the error workflow, then select it in the main workflow's Error Workflow setting. Run backend automated tests with `cd backend` then `DATABASE_URL=sqlite:///:memory: pytest -q tests` (PowerShell: `$env:DATABASE_URL='sqlite:///:memory:'; pytest -q tests`). Live n8n/Gemini and Supabase migration checks remain required before production use.
