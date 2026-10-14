# Phase 1 verification checklist

## Automated checks

From the repository root, with the backend development dependencies installed:

```powershell
python -m pip install -e "./backend[dev]"
pytest -q
python -m ruff check backend/app backend/tests
git diff --check
```

Tests cover successful qualification persistence, tier thresholds, missing leads, out-of-range model scores, idempotent retries, and rejecting a reused idempotency key with a changed payload.

## Live end-to-end check

1. Start FastAPI using the configured local `.env`:
   ```powershell
   uvicorn app.main:app --app-dir backend --reload
   ```
2. Create a lead through `POST /api/v1/leads` in Swagger at `/docs`, or use an existing test lead.
3. Confirm the lead can be retrieved using `GET /api/v1/leads/{lead_id}`.
4. Import/configure/activate the n8n workflow using `workflows/n8n/README.md`.
5. Trigger the workflow with the lead UUID and a stable `request_id`.
6. Confirm the webhook returns a qualification result.
7. Verify `GET /api/v1/leads/{lead_id}` now has the returned `score`, `tier`, and status `qualified`.
8. Verify `GET /api/v1/leads/{lead_id}/activities` contains one `lead_qualified` activity for that successful idempotency key.
9. Trigger the same request again with the same `request_id`. Confirm the same qualification ID is returned and no duplicate `lead_qualified` activity is created.
10. To check failure safety, temporarily configure an invalid Gemini credential or deliberately submit an invalid lead UUID to the webhook. The workflow should fail and must not persist a qualification. Restore the correct credential afterward.

The live n8n/Gemini/Supabase checks require credentials and running services; a local test suite alone does not prove those external services were exercised.
