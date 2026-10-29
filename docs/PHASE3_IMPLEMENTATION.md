# Phase 3 implementation notes

## Included in this batch

- Expanded the existing React dashboard with a lead profile, qualification result history, BANT scores, activity timeline, HubSpot sync action, operations view, qualification job list, and HubSpot sync counters.
- Added `GET /api/v1/leads/{lead_id}/qualification-results`.
- Added `GET /api/v1/integrations/jobs`, `GET /api/v1/integrations/hubspot/status`, `GET /api/v1/integrations/hubspot/leads/{lead_id}`, and `POST /api/v1/integrations/hubspot/leads/{lead_id}/sync`.
- Added a persisted HubSpot mapping/status model and Alembic migration `b62a3d9f14c1`.
- HubSpot contact synchronization updates an existing mapped contact, searches by exact email before creating, and stores sync status/error metadata. A HubSpot access token is only read by the backend.
- Added Dockerfiles, Docker Compose, and an Nginx config for a single-origin deployment. The database and n8n data use persistent Docker volumes.
- Updated the qualification workflow to use `LEADOPS_API_BASE_URL`, which supports local and container networking without editing API URLs in multiple nodes.

## Important limitations before public deployment

- The current project does not implement user login or workspace authorization. Do not expose the app publicly with real customer data until access control is added or an appropriate authenticated access layer is configured in front of it.
- HubSpot webhook ingestion is not implemented in this batch. The current integration is outbound contact synchronization plus exact-email lookup/reconciliation on sync. Add webhook subscriptions only if bidirectional CRM updates are required.
- HubSpot properties are limited to standard contact properties in this first integration. Qualification details are stored in LeadOps; custom HubSpot properties require confirming/creating the target properties and agreeing on the mapping.
- `POST /api/v1/integrations/hubspot/leads/{lead_id}/sync` is a synchronous operation. For large-scale use, move remote calls into a durable integration-job queue.
- The Compose stack is a self-hosting baseline, not a fully hardened public production deployment. Configure TLS, backups, network restrictions, strong secrets, access control, and provider-specific persistence before public exposure.
- n8n workflow environment access is enabled so the trusted workflow can read `LEADOPS_API_BASE_URL`. Only import trusted workflows and do not allow untrusted users to edit/execute arbitrary workflow code.

## Local verification

From `backend/`, with the project's test dependencies installed and `DATABASE_URL` set:

```powershell
python -m compileall -q app migrations
pytest -q tests
```

For the complete suite, do not use SQLite for `backend/test_db.py`; that standalone diagnostic runs PostgreSQL-specific `current_database()` and `current_user` SQL. Run it only against the configured PostgreSQL database.

## Docker quick start

1. Copy `.env.example` to `.env` and replace `POSTGRES_PASSWORD` and `N8N_ENCRYPTION_KEY` with long random values.
2. Set `HUBSPOT_ACCESS_TOKEN` only if you have a private-app token with the required contacts read/write scopes.
3. Run `docker compose up --build -d`.
4. Open the dashboard at `http://localhost:8080` and n8n at `http://localhost:5678`.
5. Import `workflows/n8n/LeadOps AI - Lead Qualification (Gemini + FastAPI) - Phase 2 Hardened.json` into n8n and reconnect its Gemini credential. Verify `LEADOPS_API_BASE_URL` is set to `http://backend:8000` in the n8n service.
6. Run the deployed qualification test before using real leads.

For hosted deployment, configure each provider's equivalent environment variables and persistent storage rather than blindly using local URLs.
