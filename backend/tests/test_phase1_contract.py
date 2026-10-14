def _create_lead(client, email="phase1.contract@example.com"):
    response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Phase",
            "last_name": "One",
            "email": email,
            "company": "Example Inc",
            "job_title": "Marketing Manager",
            "source": "phase1-test",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_list_red_flags_payload_is_persisted(client):
    lead = _create_lead(client)
    response = client.post(
        f"/api/v1/leads/{lead['id']}/qualification-results",
        headers={"Idempotency-Key": "phase1-redflags-001"},
        json={
            "model": "gemini-2.5-flash",
            "prompt_version": "bant-v1",
            "budget_score": 18,
            "authority_score": 17,
            "need_score": 21,
            "timeline_score": 20,
            "summary": "Good fit; confirm the available budget.",
            "red_flags": ["Budget is not confirmed"],
            "talking_points": ["Confirm budget approval"],
            "evidence": {"budget": "Not supplied"},
            "confidence": 0.82,
        },
    )

    assert response.status_code == 201
    result = response.json()
    assert result["total_score"] == 76
    assert result["tier"] == "hot"
    assert result["evidence"]["red_flags"] == ["Budget is not confirmed"]
    assert result["evidence"]["talking_points"] == ["Confirm budget approval"]


def test_invalid_qualification_does_not_change_lead_status(client):
    lead = _create_lead(client, "phase1.invalid@example.com")
    response = client.post(
        f"/api/v1/leads/{lead['id']}/qualification-results",
        json={
            "model": "gemini-2.5-flash",
            "prompt_version": "bant-v1",
            "budget_score": 26,
            "authority_score": 20,
            "need_score": 20,
            "timeline_score": 20,
            "summary": "This must not be persisted.",
            "red_flags": [],
            "talking_points": [],
            "evidence": {},
            "confidence": 0.5,
        },
    )

    assert response.status_code == 422
    current = client.get(f"/api/v1/leads/{lead['id']}").json()
    assert current["status"] == "new"
    assert current["score"] is None
    assert current["tier"] is None

    activities = client.get(f"/api/v1/leads/{lead['id']}/activities").json()
    assert not any(activity["type"] == "lead_qualified" for activity in activities)
