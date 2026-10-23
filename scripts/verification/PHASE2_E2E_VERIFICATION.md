# LeadOps AI 2.0 — Phase 2 End-to-End Verification

## Purpose

Run one consolidated smoke test across the local FastAPI backend, the n8n qualification webhook, Gemini-backed qualification, result persistence, and job status. The script reports each assertion and exits with code `0` only if every check passes.

This is intentionally not a full regression suite. It avoids repeating the separately verified idempotency test and does not deliberately trigger destructive or provider-failure scenarios.

## Preconditions

- Run from the LeadOps AI 2.0 project environment.
- FastAPI is available at `http://127.0.0.1:8000`.
- The n8n instance is running at `http://localhost:5678`.
- The active workflow `LeadOps AI - Lead Qualification (Gemini + FastAPI) - Phase 2 Hardened` is enabled.
- Gemini credentials are configured in n8n.
- The test lead exists. The default lead ID is `051a79ca-e7da-4b31-8b9f-494aa08d44a3`.
- The workflow response returns `success`, `lead_id`, `result_id`, `job_id`, and `status`.

## Run

Save `test_phase2_e2e.ps1` in the repository, for example under `scripts/verification/`, then run from PowerShell:

```powershell
.\scripts\verification\test_phase2_e2e.ps1
```

If saved in a different location, run that path instead. If PowerShell blocks local scripts for this session, use:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\verification\test_phase2_e2e.ps1
```

Optional overrides:

```powershell
.\scripts\verification\test_phase2_e2e.ps1 `
  -ApiBaseUrl "http://127.0.0.1:8000" `
  -WebhookUrl "http://localhost:5678/webhook/leadops-qualify" `
  -LeadId "YOUR-EXISTING-LEAD-UUID"
```

Each run creates a unique request ID unless `-RequestId` is supplied. Do not supply an old request ID for a normal fresh end-to-end run.

## What it checks

1. `GET /health` responds.
2. `GET /api/v1/leads/{lead_id}` returns the selected lead.
3. The n8n webhook completes and reports success.
4. The webhook returns the expected lead ID, result ID, job ID, and `succeeded` status.
5. The backend job list contains the job for this exact request ID.
6. The persisted job ID and result ID match the webhook response.
7. The persisted job status is `succeeded` and `last_error` is blank.

## Interpreting results

- `PHASE 2 E2E VERIFICATION: PASS`: all checks in this script passed.
- `PHASE 2 E2E VERIFICATION: FAIL`: at least one assertion failed. Use the named check, n8n execution view, and FastAPI logs to diagnose only that failure.
- If `/health` fails, the script stops early because downstream results would not be meaningful.
- A webhook timeout may mean the workflow is still running or a provider call is delayed; inspect n8n before retrying to avoid unintentionally creating another execution.

## Scope and limitations

- Idempotency has been reported as already working and is not re-tested here.
- This smoke test does not intentionally test malformed Gemini output, forced Gemini/API outages, retry exhaustion, or concurrent requests.
- It verifies that the result ID is saved on the job and matches the webhook response. It does not independently fetch the qualification result body because no GET result endpoint has been confirmed.
- This script tests the live local integration and therefore requires the backend, n8n, and Gemini credentials to be available.

## Phase 2 closeout checklist

- [ ] Run this script once and retain the terminal output with the commit notes.
- [ ] Run the existing backend test suite once after the latest workflow/backend changes.
- [ ] Review `git diff` and `git status`.
- [ ] Ensure `.env`, API keys, tokens, local databases, logs, and temporary/debug artifacts are not staged.
- [ ] Commit the Phase 2 implementation, test script, and documentation together.

Suggested commit message:

```text
test: add Phase 2 end-to-end verification
```
