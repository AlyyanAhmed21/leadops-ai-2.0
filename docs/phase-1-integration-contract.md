# Phase 1 integration contract

## Architecture

- PostgreSQL (through FastAPI) remains the canonical store.
- n8n orchestrates a qualification run.
- Gemini produces a proposed BANT assessment; the workflow validates it before calling FastAPI.
- FastAPI calculates the authoritative total and tier and persists the result, lead score/tier/status, and `lead_qualified` activity in one transaction.
- A model/API failure before the persistence request does not update the lead.

## Trigger

Activate the n8n workflow and POST JSON to its `leadops-qualify` webhook:

```json
{
  "lead_id": "UUID of an existing lead",
  "request_id": "stable-client-generated-id-for-retries"
}
```

`request_id` is recommended. Reuse the same value when the caller retries the same logical request. If omitted, n8n uses the execution ID, which makes node-level retries safe but cannot deduplicate separate webhook executions.

The webhook expects an existing lead ID, not arbitrary lead data. It reads the current lead from FastAPI before asking Gemini to qualify it.

## FastAPI calls

1. `GET {LEADOPS_API_BASE_URL}/api/v1/leads/{lead_id}`
2. `POST {LEADOPS_API_BASE_URL}/api/v1/leads/{lead_id}/qualification-results`

The second call sends `Idempotency-Key: {stable-key}` and a validated payload:

```json
{
  "model": "gemini-2.5-flash",
  "prompt_version": "bant-v1",
  "budget_score": 20,
  "authority_score": 20,
  "need_score": 20,
  "timeline_score": 20,
  "summary": "Concise evidence-based assessment.",
  "red_flags": ["Budget needs confirmation"],
  "talking_points": ["Confirm the approved budget"],
  "evidence": {
    "budget": "Evidence from lead-provided information",
    "authority": "Evidence from lead-provided information",
    "need": "Evidence from lead-provided information",
    "timeline": "Evidence from lead-provided information"
  },
  "confidence": 0.9
}
```

The `red_flags` field accepts either a list of strings (Phase 1 format) or the legacy string format. The API stores it with `talking_points` in the result's `evidence` JSON. It calculates `total_score` as the sum of the four scores and sets tier to `hot` (75–100), `warm` (50–74), or `cold` (0–49).

Success returns the persisted qualification result. Reusing the same idempotency key and identical payload returns the original result with HTTP 200. Reusing it with a different payload returns HTTP 409.

## Failure behavior

- The workflow validates all four scores are integers in the 0–25 range, confidence is 0–1, and required fields are present before it writes anything.
- Gemini and FastAPI HTTP request nodes retry transient errors up to three times.
- If lead lookup, Gemini, parsing, validation, or persistence fails, the workflow execution fails and the webhook returns an error. No qualification write is made unless all model output checks pass and the persistence call succeeds.
- A timeout after FastAPI commits can make the client uncertain whether the write succeeded. Retry with the same `request_id` to make the persistence operation idempotent.
- A different idempotency key represents a new qualification attempt. The current data model permits multiple qualification results for a lead.

## Security and credentials

- Never put API keys in the workflow JSON.
- Configure a Gemini API key in an n8n **Header Auth** credential with header name `x-goog-api-key`; select that credential on the Gemini HTTP Request node after import.
- The workflow's FastAPI base URL is a normal URL field. Set it to a URL reachable from the n8n runtime. If n8n runs in Docker and FastAPI runs on the host, `http://host.docker.internal:8000` is a common Windows/macOS setting; if both are in the same Compose network, use the API service name.
- The workflow webhook is unauthenticated in the export for easy local import. Do not expose it publicly as-is. Keep it on a trusted local network or add n8n webhook authentication/reverse-proxy protection before public deployment.
- The current FastAPI API does not implement authentication. Do not expose it directly to an untrusted network.
