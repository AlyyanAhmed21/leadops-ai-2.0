# LeadOps AI 2.0

LeadOps AI is a lead-management API with AI-assisted BANT qualification.

## Architecture

- **FastAPI + SQLAlchemy** provides lead, activity, and qualification APIs.
- **PostgreSQL/Supabase** is the canonical database.
- **n8n** orchestrates the qualification workflow.
- **Gemini** returns a structured BANT assessment that is validated before persistence.

## Quick start (Windows PowerShell)

1. Create/activate your Python environment.
2. Install the backend and development dependencies:
   ```powershell
   python -m pip install -e "./backend[dev]"
   ```
3. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` for your database. Never commit `.env`.
4. Start the API:
   ```powershell
   uvicorn app.main:app --app-dir backend --reload
   ```
5. Open Swagger at `http://127.0.0.1:8000/docs`.
6. Run tests and lint:
   ```powershell
   pytest -q
   python -m ruff check backend/app backend/tests
   ```

## Phase 1: AI qualification workflow

Import `workflows/n8n/leadops_ai_qualification.json` into n8n and follow `workflows/n8n/README.md`. The workflow fetches an existing lead, asks Gemini for BANT scores and supporting details, validates the response, and posts it to the qualification API with an idempotency key.

See:
- `docs/phase-1-integration-contract.md` for the API and retry contract.
- `docs/phase-1-testing.md` for automated and live verification.

## API endpoints

- `GET /health`
- `POST /api/v1/leads`
- `GET /api/v1/leads`
- `GET /api/v1/leads/{lead_id}`
- `PATCH /api/v1/leads/{lead_id}`
- `POST /api/v1/leads/{lead_id}/activities`
- `GET /api/v1/leads/{lead_id}/activities`
- `POST /api/v1/leads/{lead_id}/qualification-results`

## Security note

The current API does not include authentication, and the included n8n webhook is unauthenticated for local development. Do not expose either service directly to the public internet without adding authentication and network protections. Keep credentials in local environment files or n8n credentials, not in source control or workflow exports.
