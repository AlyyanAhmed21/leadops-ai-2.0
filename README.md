# LeadOps AI 2.0

> **Project vision and working context**
>
> LeadOps AI 2.0 is an AI-assisted lead management and qualification
> system for agencies and sales teams. It combines an internal CRM,
> explainable lead qualification, workflow orchestration, and planned
> HubSpot synchronization in one demonstrable application.
>
> This README is the project's source of truth for its purpose, current
> state, agreed scope, and remaining implementation phases. Update it
> when a scope decision changes; do not silently assume unrecorded
> features are part of the plan.

## 1. Product vision

Build a practical, production-minded lead operations platform that lets
a team manage leads in its own CRM, qualify them using deterministic
scoring and LLM-assisted evidence extraction, orchestrate repeatable
automation, and synchronize selected data with HubSpot.

The goal is not to build an endlessly expanding CRM. The goal is a
focused, reliable product that: - stores and manages lead information in
the application's own backend rather than depending on Google Sheets as
the system of record; - makes qualification results useful and
inspectable, including scores, summaries, evidence, red flags, and
suggested talking points; - runs integrations through trackable,
idempotent jobs with retry/recovery paths; - provides a React dashboard
over real persisted backend data; - can be deployed and demonstrated
honestly to a prospective agency client.

## 2. Product boundaries and principles

### Core principles

-   **Backend is the source of truth.** Google Sheets may be used for
    testing or ancillary workflows, but lead management must not depend
    on it.
-   **Deterministic where possible.** Use explicit scoring rules for
    predictable decisions; use an LLM to extract and summarize evidence,
    not as an opaque replacement for all business logic.
-   **Reliable automation.** Use idempotency, persisted job state,
    retries, and recoverable error handling for integration work.
-   **Evidence over unsupported claims.** Qualification output should
    preserve useful evidence and explain why a lead received its result.
-   **Test the real flow.** Each phase must have a concrete exit gate,
    including end-to-end checks where relevant.
-   **Keep scope controlled.** Prefer completing the planned product
    over adding speculative features. A phase is complete when its
    acceptance criteria pass.
-   **Document reality.** Clearly distinguish implemented functionality
    from planned functionality in the README, demo, and project claims.

### In scope

-   Internal CRM and lead management
-   Lead identity resolution
-   Activities, pipelines, and lead profiles
-   Deterministic lead scoring plus LLM-assisted evidence extraction
-   n8n orchestration and persisted qualification jobs
-   HubSpot contact synchronization and reconciliation
-   React dashboard and operational visibility
-   Deployment, monitoring, documentation, and a polished project demo

Features not listed above should not be added without an explicit
decision. Keep this focused rather than turning it into a
general-purpose CRM.

## 3. Architecture and technology direction

The current implementation uses: - **Backend/API:** Python with
FastAPI - **Workflow orchestration:** n8n - **LLM qualification:**
Google Gemini through the n8n workflow - **Database:** relational
database and migrations, with persisted lead, qualification-result, and
qualification-job records - **Frontend:** React dashboard planned for a
later phase - **CRM integration:** HubSpot synchronization planned for a
later phase

The precise production hosting, database service, authentication
configuration, and deployment topology must be documented when selected
and verified. Do not infer that local development configuration is
production-ready.

### Current local development endpoints

-   FastAPI: `http://127.0.0.1:8000`
-   n8n qualification webhook:
    `http://localhost:5678/webhook/leadops-qualify`

These are local development endpoints, not public production URLs.

## Phase 3 implementation status (code batch)

The repository now includes the first coordinated Phase 3 code batch. See `docs/PHASE3_IMPLEMENTATION.md` for implementation details and limitations. It includes a React lead profile/operations view, a qualification-results list endpoint, HubSpot contact sync tracking and outbound sync endpoint, a migration, Docker Compose scaffolding, and an environment-configurable n8n API base URL.

**Not yet live-verified:** HubSpot API credentials, a deployed stack, TLS/public hosting, and the full browser-to-n8n-to-HubSpot flow. The app does not yet have user login/workspace authorization, so it must not be publicly exposed with real lead data until an authenticated access layer is in place. HubSpot webhook ingestion is not part of this batch.

## 4. Qualification workflow

The qualification workflow accepts a lead identifier and request
identifier, validates the request, creates or retrieves a qualification
job, fetches the lead from the API, requests qualification from Gemini,
validates the structured output, persists the qualification result,
updates the job, and returns the relevant identifiers and status.

Qualification output currently includes: - BANT dimensions: budget,
authority, need, and timeline - Individual dimension scores - Summary -
Red flags - Up to three talking points - Evidence payload - Confidence -
Model and prompt-version metadata

The workflow uses request/idempotency keys and persisted job state so
executions can be traced. Success and failure handling should remain
explicit and testable.

## 5. Phase plan and status

The original plan had Phases 0--5. Phases 0, 1, and 2 are considered
complete. To reduce schedule and implementation overhead, the remaining
original Phases 3, 4, and 5 are consolidated into **two delivery
phases**. The consolidation changes the schedule, not the product goals.

### Phase 0 --- Architecture and repository setup --- COMPLETE

**Scope** - Inspect existing workflow JSON and inventory reusable
logic - Document requirements and architecture - Select deployment
services and repository conventions - Establish database schema and
migrations

**Exit gate** - Architecture documented - Schema migrated - Development
environment reproducible

### Phase 1 --- Backend and internal CRM --- COMPLETE

**Scope** - Authentication and workspace permissions - Lead CRUD and
identity resolution - Activities and pipelines - Automated backend tests

**Exit gate** - Users can manage leads safely without relying on Google
Sheets

### Phase 2 --- Qualification and orchestration --- COMPLETE

**Scope** - Deterministic scoring and LLM-assisted evidence extraction -
Evaluation-dataset foundations - n8n qualification workflows -
Idempotent actions and retryable integration jobs - Success- and
failure-path testing

**Verified closeout** - Phase 2 end-to-end verification: **12 checks
passed, 0 failed** - Backend test suite: **47 passed** - Qualification
result and job state were persisted and matched in the successful
end-to-end run - Changes pushed to `main`

**Git baseline** - Commit: `dee7b2a` - Message:
`feat: complete Phase 2 lead qualification workflow` - Repository:
https://github.com/AlyyanAhmed21/leadops-ai-2.0

Treat this commit as the Phase 2 baseline unless later repository
history supersedes it.

### Phase 3 --- Deployment, HubSpot integration, and operational dashboard --- NEXT

This combines original Phase 3 (HubSpot and deployment) with the
essential operational portions of original Phase 4 (React dashboard).
The aim is to get the core system deployed and usable without spending
too long on dashboard polish.

**Scope** 1. **Deployment foundation** - Select and configure production
hosting and database services. - Separate local development settings
from production environment variables and secrets. - Deploy FastAPI and
n8n in a documented, reproducible way. - Configure health checks, logs,
and basic operational visibility. 2. **HubSpot synchronization** -
Synchronize internal leads with HubSpot contacts. - Persist external ID
mappings and define system-of-record rules for mapped fields. -
Implement reconciliation for missing, changed, or duplicate records. -
Handle HubSpot webhooks where needed, with validation and safe
processing. - Make sync operations idempotent and recoverable after
transient failures. 3. **Minimum viable React dashboard** - Overview
with key counts and statuses - Lead list and lead detail/profile views -
Qualification results and activity timeline - Basic pipeline view -
Automation/job status and failure visibility - Real persisted backend
data, not mock-only screens 4. **Integration and release checks** - Test
the deployed API, workflow, database, and HubSpot integration
together. - Verify recovery from a failed or interrupted sync. -
Document deployment, configuration, and troubleshooting.

**Exit gate** - The deployed application completes an end-to-end lead
qualification flow. - HubSpot synchronization works with external ID
mapping and reconciliation. - A sync failure can be diagnosed and
retried/recovered. - The dashboard operates against the deployed backend
and displays real persisted data.

**Scope guard:** The dashboard should be functional and clear, not a
design-system project. Defer advanced analytics and visual polish to
Phase 4 unless needed for core usability.

### Phase 4 --- Productization, analytics, and demo readiness --- IMPLEMENTED; VALIDATION PARTIAL

This combines the remaining parts of original Phase 4 with original
Phase 5 (commercial polish). Focus on making the product reliable,
understandable, and presentable to a prospective agency client.

**Scope** 1. **Controlled follow-ups** - Add follow-up automation with
explicit safeguards, eligibility rules, and duplicate-send prevention. -
Keep human review/approval where appropriate; do not send uncontrolled
outreach. 2. **Analytics and qualification quality** - Source
analytics - Configurable ideal-customer-profile (ICP) rules - Evaluation
reports for qualification quality and consistency - Basic operational
analytics for workflow outcomes and failures 3. **Reliability and
monitoring** - Review logs, errors, retry behavior, and failure
recovery - Add practical monitoring/alerts for important failures - Test
key permissions, validation, and integration edge cases 4. **Onboarding
and documentation** - Setup and deployment guide - Environment-variable
reference - Workflow and architecture overview - Troubleshooting guide
and known limitations 5. **Polished project demonstration** - Record a
concise, truthful end-to-end demo - Show lead creation/management,
qualification, persisted results, HubSpot sync, dashboard, and
recovery/monitoring where implemented - Update screenshots and project
documentation - Ensure every public claim matches tested behavior

**Exit gate** - Release checklist passes. - Setup and onboarding
documentation is usable. - Key integration and qualification flows have
tests. - A prospective agency client can be shown the product end to end
without relying on mock data or overstated claims.

## 6. Delivery rules

To prevent the project from dragging on: 1. Work on one phase at a time.
2. Before implementation, write a short task list with explicit
acceptance criteria. 3. Avoid opportunistic refactors unrelated to the
active phase. 4. Prefer the smallest reliable implementation that passes
the exit gate. 5. Run relevant automated tests and one end-to-end
verification before declaring a phase complete. 6. Update this README
only when implementation status or an agreed scope decision changes. 7.
At the end of each phase, record the commit hash, test results, known
limitations, and next phase's first task.

## 7. Current status and next action

**Current status:** Phases 0--2 are complete. Phase 3 has a working local implementation with deployment/live-integration validation remaining. Phase 4 is implemented and partially validated; see `reports/PHASE4_VALIDATION_REPORT.md` for exact evidence and remaining blockers.

**Next action:** Review `reports/FINAL_TECHNICAL_HANDOFF.md` for the final
validated baseline, local service blockers, manual checks, and deferred
product decisions. Keep public deployment blocked until authentication
and the remaining operational decisions are resolved.

## 8. Known limitations and items to verify

Confirm these from the current repository and deployment before claiming
they are production-ready: - Production hosting and database provider -
Production secrets and environment configuration -
Authentication/workspace-permission behavior in the deployed
environment - Exact HubSpot field mapping, conflict policy, and webhook
requirements - Follow-up delivery channel and human-approval rules -
Monitoring/alerting provider and thresholds - Evaluation dataset
coverage and quality thresholds

These are verification items, not assumptions that the features are
already implemented.
