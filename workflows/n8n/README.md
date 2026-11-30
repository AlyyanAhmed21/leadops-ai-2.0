# n8n workflows — Phase 2 / NA10

Import both JSON exports:

1. `LeadOps AI - Lead Qualification (Gemini + FastAPI) - Phase 2 Hardened.json` — main qualification workflow.
2. `LeadOps AI - NA10 Error Recovery.json` — error workflow that attempts to mark an associated job retryable when the main workflow fails.

## Configure

The current qualification export fetches the persisted ICP profile from /api/v1/leads/qualification/icp before each Gemini run. Apply the Phase 4 migration first. The profile is context only; the workflow retains evidence-only BANT scoring.

1. In the main workflow's **Validate Trigger** code node, set `apiBaseUrl` to the FastAPI URL reachable from n8n (for Docker on the host, often `http://host.docker.internal:8000`). Do not take API URLs from webhook payloads.
2. Configure the Gemini node credentials in n8n. Credentials are deliberately not exported.
3. Activate the error-recovery workflow and select it as the main workflow's **Error Workflow** in workflow settings.
4. Activate the main workflow and use its production webhook URL.
5. Keep FastAPI and the webhook private or behind authentication; the current API does not implement service-to-service authentication.

## Trigger

```powershell
$body = @{ lead_id = "YOUR_EXISTING_LEAD_UUID"; request_id = "qualify-YOUR_EXISTING_LEAD_UUID-001" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "YOUR_N8N_PRODUCTION_WEBHOOK_URL" -ContentType "application/json" -Body $body
```

Reuse the same `request_id` for retries of the same logical qualification. The main workflow creates/reuses a qualification job, records attempts, persists the result using an idempotency key, then marks the job succeeded. n8n retries transient HTTP node failures up to three attempts. The separate error workflow attempts to mark failed executions `retryable`; if n8n does not retain the expected node output in the error payload, it logs that it could not recover the job identifiers and manual inspection is needed.

The current export branches on the job's existing state:

| Job state | Response |
|---|---|
| `succeeded` | The existing result is returned and nothing runs again |
| `running` | HTTP 202 |
| `queued` | The workflow runs |
| Anything else, including `retryable` | HTTP 409 |

So a job that the error workflow marked `retryable` is **not** re-run when the same `request_id` is sent again. Send a new `request_id` to start a fresh qualification attempt.

## What to verify in the actual n8n instance

The exported JSON can be parsed locally, but n8n's exact error execution payload and the Gemini credential/model must be verified in your instance. Test both successful qualification and deliberate Gemini/API failure before relying on recovery in production.
