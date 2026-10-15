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


## Phase 1 update: persistent qualification notes

This update adds an optional `qualification_notes` field to leads. Notes can be
supplied when creating a lead and edited later through `PATCH /api/v1/leads/{id}`.
The dashboard includes notes on lead creation and a Notes action for editing
existing records. The n8n workflow reads the saved notes from the lead API;
there are no lead-specific discovery notes hardcoded into the workflow.

### Apply the database migration

From the repository root in PowerShell, with the project's `leadops` environment
active and `backend/.env` configured:

```powershell
cd backend
alembic upgrade head
cd ..
```

Restart the FastAPI backend after applying the migration. Import the updated
workflow JSON from `workflows/n8n/LeadOps AI - Lead Qualification (Gemini + FastAPI).json`
into n8n, or update the existing workflow's **Prepare Gemini Request** node with
the version in that export. Re-check the API base URL and Gemini credential after
import; credentials are managed inside n8n and are not included in the export.

### Regression tests

```powershell
$env:DATABASE_URL = "sqlite://"
python -m pytest backend/tests -v
Remove-Item Env:DATABASE_URL
```

The test suite was run against SQLite in this package: **36 tests passed**.
The live PostgreSQL migration and live n8n workflow still need to be applied and
verified in the user's environment.
