# Phase 4 local onboarding and demo guide

This guide uses the repository's local Windows/Conda, Vite, FastAPI, and n8n arrangement. The repository documents the Vite command but does not define a backend start script; the backend command below follows the `app.main:app` entry point and `fastapi[standard]` dependency. Startup commands were not executed during this implementation mission.

## Prerequisites and configuration

- Use the existing `leadops` Conda environment; do not recreate it for this handoff.
- Configure `DATABASE_URL` in `backend/.env` using the project's existing environment. Do not paste credentials into the frontend or reports.
- Apply pending additive migrations from the repository root with `alembic upgrade head` after confirming the target database URL. Phase 4 adds `icp_profiles`; no data reset is required.
- For real qualification, run n8n privately, import the updated `workflows/n8n/LeadOps AI - Lead Qualification (Gemini + FastAPI) - Phase 2 Hardened.json`, retain/reselect its Gemini credential in n8n, and set `LEADOPS_API_BASE_URL` to the API address reachable from n8n. The exported workflow fetches the current ICP profile for each run.
- HubSpot sync requires backend-only `HUBSPOT_ACCESS_TOKEN`. Do not use a real CRM unless you intend to sync the selected lead.

## Local startup commands

Start the API in one PowerShell terminal:

```powershell
cd F:\AgenticAI\leadops-ai-2.0\backend
conda activate leadops
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in another terminal:

```powershell
cd F:\AgenticAI\leadops-ai-2.0\frontend
npm run dev
```

Open the Vite URL printed in the terminal (the documented local URL is `http://localhost:5173`). The Vite proxy forwards `/api` to FastAPI and `/n8n` to local n8n. Follow existing n8n operational setup in `workflows/n8n/README.md`; preserve its saved encryption key and instance data.

## Practical demonstration path

1. Open ICP settings, review the starter JSON, and save a clear target profile. It is workspace-wide and affects future workflow context; it does not rescore historical leads.
2. Add a real prospect with a truthful source and evidence in Qualification notes. This feature adds no sample lead or synthetic metrics.
3. Run qualification only when the local n8n workflow and Gemini credential are configured. Review persisted BANT scores, evidence, and suggested talking points in the lead profile.
4. Use Analytics to inspect source counts/conversion and aggregate workflow outcomes. Small or empty datasets are shown as such. Qualification aggregates are not an accuracy estimate.
5. Use Operations to review persisted job and HubSpot status. HubSpot sync sends a real contact update/create request, so invoke it intentionally.

## Limits

- The current app has no login or workspace authorization. Keep it local/private; do not expose it with real lead data.
- Follow-up talking points are suggestions, not approved or sent messages. No outbound channel, approver, duplicate-send ledger, monitoring provider, or alert threshold is configured.
- Containerized startup is not a Phase 4 path here; the known Docker/Compose issue remains separate.
