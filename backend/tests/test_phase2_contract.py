import pytest
from app.services.scoring import calculate_score

@pytest.mark.parametrize(("scores", "total", "tier"), [
    ((0, 0, 0, 0), 0, "cold"),
    ((12, 12, 12, 13), 49, "cold"),
    ((13, 12, 12, 13), 50, "warm"),
    ((18, 18, 19, 19), 74, "warm"),
    ((19, 19, 19, 18), 75, "hot"),
    ((25, 25, 25, 25), 100, "hot"),
])
def test_deterministic_score_boundaries(scores, total, tier):
    result = calculate_score(*scores)
    assert result.total == total
    assert result.tier == tier

@pytest.mark.parametrize("scores", [(-1, 0, 0, 0), (26, 0, 0, 0), (1.5, 0, 0, 0), (True, 0, 0, 0)])
def test_invalid_component_scores_are_rejected(scores):
    with pytest.raises(ValueError):
        calculate_score(*scores)


def test_qualification_notes_can_be_created_and_updated(client):
    payload = {
        "first_name": "Phase", "last_name": "Two", "email": "phase2-notes@example.com",
        "qualification_notes": "Budget approved; timeline this quarter."
    }
    created = client.post("/api/v1/leads", json=payload)
    assert created.status_code == 201, created.text
    lead_id = created.json()["id"]
    assert created.json()["qualification_notes"] == payload["qualification_notes"]
    updated = client.patch(f"/api/v1/leads/{lead_id}", json={"qualification_notes": "Updated evidence for budget and timeline."})
    assert updated.status_code == 200, updated.text
    assert updated.json()["qualification_notes"] == "Updated evidence for budget and timeline."


def test_qualification_job_request_is_idempotent(client):
    created = client.post("/api/v1/leads", json={"first_name":"Job", "email":"phase2-job@example.com"})
    lead_id = created.json()["id"]
    first = client.post(f"/api/v1/leads/{lead_id}/qualification-jobs", json={"request_id":"same-attempt-001"})
    second = client.post(f"/api/v1/leads/{lead_id}/qualification-jobs", json={"request_id":"same-attempt-001"})
    assert first.status_code == 202, first.text
    assert second.status_code == 202, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["status"] == "queued"


def test_qualification_job_lifecycle_and_invalid_transition(client):
    created = client.post("/api/v1/leads", json={"first_name":"Lifecycle", "email":"phase2-life@example.com"})
    lead_id = created.json()["id"]
    job = client.post(f"/api/v1/leads/{lead_id}/qualification-jobs", json={"request_id":"lifecycle-001"}).json()
    running = client.patch(f"/api/v1/leads/{lead_id}/qualification-jobs/{job['id']}", json={"status":"running"})
    assert running.status_code == 200, running.text
    assert running.json()["attempt_count"] == 1
    succeeded = client.patch(f"/api/v1/leads/{lead_id}/qualification-jobs/{job['id']}", json={"status":"succeeded"})
    assert succeeded.status_code == 200, succeeded.text
    assert succeeded.json()["completed_at"] is not None
    rejected = client.patch(f"/api/v1/leads/{lead_id}/qualification-jobs/{job['id']}", json={"status":"running"})
    assert rejected.status_code == 409


def test_qualification_job_retryable_can_retry(client):
    created = client.post("/api/v1/leads", json={"first_name":"Retry", "email":"phase2-retry@example.com"})
    lead_id = created.json()["id"]
    job = client.post(f"/api/v1/leads/{lead_id}/qualification-jobs", json={"request_id":"retry-001"}).json()
    for status in ("running", "retryable", "running"):
        response = client.patch(f"/api/v1/leads/{lead_id}/qualification-jobs/{job['id']}", json={"status":status, "last_error":"temporary timeout" if status == "retryable" else None})
        assert response.status_code == 200, response.text
    assert response.json()["attempt_count"] == 2
