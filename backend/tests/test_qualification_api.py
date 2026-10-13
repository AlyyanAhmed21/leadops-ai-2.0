def create_test_lead(client):
    response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alex",
            "last_name": "Morgan",
            "email": "alex.morgan@example.com",
            "company": "Example Corp",
            "job_title": "Operations Director",
            "source": "test",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_create_qualification_result(client):
    lead = create_test_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead['id']}/qualification-results",
        json={
            "model": "gemini-2.5-flash",
            "prompt_version": "bant-v1",
            "budget_score": 20,
            "authority_score": 18,
            "need_score": 23,
            "timeline_score": 21,
            "summary": "Strong need with a near-term timeline.",
            "red_flags": "Budget needs confirmation.",
            "talking_points": [
                "Confirm the available budget.",
                "Identify the final decision-maker.",
            ],
            "evidence": {
                "budget": "Budget range supplied",
                "authority": "Operations Director",
            },
            "confidence": 0.85,
        },
    )

    assert response.status_code == 201
    result = response.json()

    assert result["lead_id"] == lead["id"]
    assert result["total_score"] == 82
    assert result["tier"] == "hot"
    assert result["reasoning"] == "Strong need with a near-term timeline."
    assert result["evidence"]["red_flags"] == "Budget needs confirmation."

    updated_lead = client.get(f"/api/v1/leads/{lead['id']}").json()
    assert updated_lead["score"] == 82
    assert updated_lead["tier"] == "hot"
    assert updated_lead["status"] == "qualified"


def test_qualification_tier_thresholds(client):
    lead = create_test_lead(client)

    test_cases = [
        (75, "hot"),
        (74, "warm"),
        (50, "warm"),
        (49, "cold"),
    ]

    for index, (score, expected_tier) in enumerate(test_cases):
        response = client.post(
            f"/api/v1/leads/{lead['id']}/qualification-results",
            json={
                "model": "gemini-2.5-flash",
                "prompt_version": "bant-v1",
                "budget_score": score // 4,
                "authority_score": score // 4,
                "need_score": score // 4,
                "timeline_score": score - 3 * (score // 4),
                "summary": f"Threshold test {index}",
            },
        )

        assert response.status_code == 201
        assert response.json()["total_score"] == score
        assert response.json()["tier"] == expected_tier


def test_qualification_result_requires_existing_lead(client):
    from uuid import uuid4

    response = client.post(
        f"/api/v1/leads/{uuid4()}/qualification-results",
        json={
            "model": "gemini-2.5-flash",
            "prompt_version": "bant-v1",
            "budget_score": 20,
            "authority_score": 20,
            "need_score": 20,
            "timeline_score": 20,
            "summary": "Test result",
        },
    )

    assert response.status_code == 404


def test_qualification_rejects_out_of_range_scores(client):
    lead = create_test_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead['id']}/qualification-results",
        json={
            "model": "gemini-2.5-flash",
            "prompt_version": "bant-v1",
            "budget_score": 26,
            "authority_score": 20,
            "need_score": 20,
            "timeline_score": 20,
            "summary": "Invalid score test",
        },
    )

    assert response.status_code == 422
    
def test_qualification_idempotency_returns_original_result(client):
    lead = create_test_lead(client)
    url = f"/api/v1/leads/{lead['id']}/qualification-results"
    headers = {"Idempotency-Key": "retry-test-alex-001"}

    payload = {
        "model": "gemini-2.5-flash",
        "prompt_version": "bant-v1",
        "budget_score": 20,
        "authority_score": 18,
        "need_score": 23,
        "timeline_score": 21,
        "summary": "Strong need with a near-term timeline.",
    }

    first = client.post(url, headers=headers, json=payload)
    second = client.post(url, headers=headers, json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]

    activities_response = client.get(
        f"/api/v1/leads/{lead['id']}/activities"
    )
    assert activities_response.status_code == 200

    qualification_activities = [
        activity
        for activity in activities_response.json()
        if activity["type"] == "lead_qualified"
    ]
    assert len(qualification_activities) == 1


def test_idempotency_key_rejects_different_payload(client):
    lead = create_test_lead(client)
    url = f"/api/v1/leads/{lead['id']}/qualification-results"
    headers = {"Idempotency-Key": "retry-test-alex-002"}

    payload = {
        "model": "gemini-2.5-flash",
        "prompt_version": "bant-v1",
        "budget_score": 20,
        "authority_score": 18,
        "need_score": 23,
        "timeline_score": 21,
        "summary": "Original qualification.",
    }

    first = client.post(url, headers=headers, json=payload)
    assert first.status_code == 201

    changed_payload = {
        **payload,
        "summary": "Different qualification.",
    }
    second = client.post(
        url,
        headers=headers,
        json=changed_payload,
    )

    assert second.status_code == 409
