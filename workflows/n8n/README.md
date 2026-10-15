# n8n workflow: LeadOps AI Qualification

Import `leadops_ai_qualification.json` into n8n.

## Configure after import

1. Open **Validate Trigger** and change the `apiBaseUrl` constant to a URL reachable from n8n. The exported default is `http://host.docker.internal:8000`. Do not accept API URLs from webhook request bodies.
2. Open the **Call Gemini** node and create/select an n8n **Header Auth** credential:
   - Name: `x-goog-api-key` (credential display name can be anything)
   - Header name: `x-goog-api-key`
   - Header value: your Gemini API key
3. Save the credential in n8n. It is intentionally not included in the export.
4. Activate the workflow.
5. Copy the production webhook URL displayed by n8n after activation.

## Trigger example

```powershell
$body = @{
  lead_id = "YOUR_EXISTING_LEAD_UUID"
  request_id = "qualify-YOUR_EXISTING_LEAD_UUID-001"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "YOUR_N8N_PRODUCTION_WEBHOOK_URL" `
  -ContentType "application/json" `
  -Body $body
```

Use the same `request_id` when retrying the same logical request. The API returns the existing result when the same key and payload are submitted again.

## Expected result

A successful response contains the stored qualification result, including `id`, `lead_id`, BANT component scores, `total_score`, `tier`, `reasoning`, `evidence`, `confidence`, and `created_at`. The workflow only writes the qualification after Gemini output passes validation.

For local n8n running in Docker with FastAPI on the host, `host.docker.internal` commonly works. If both services share a Docker network, use the FastAPI service name instead. Do not expose the unauthenticated webhook or unauthenticated FastAPI API publicly.


## Qualification notes

The workflow reads `qualification_notes` directly from the lead returned by
`GET /api/v1/leads/{lead_id}`. Notes are persisted on the lead and can be
provided when creating a lead or updated with `PATCH /api/v1/leads/{lead_id}`.
No lead-specific names, emails, or discovery notes are hardcoded in the workflow.

If notes are absent, Gemini should identify missing BANT evidence and suggest
follow-up questions instead of inventing facts. Scores are determined by Gemini
from the evidence it receives; the backend calculates the total and tier.
