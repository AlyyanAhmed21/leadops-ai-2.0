def test_icp_profile_defaults_persists_and_updates(client):
    default = client.get("/api/v1/leads/qualification/icp")
    assert default.status_code == 200
    assert default.json()["name"] == "Default ICP"
    assert default.json()["criteria"]["target_industries"] == []

    payload = {
        "name": "Agency ICP",
        "criteria": {
            "target_industries": ["SaaS"],
            "target_job_roles": ["Operations Director"],
            "company_size": "25-200",
            "priority_needs": ["lead qualification"],
            "budget_guidance": "Evidence of funded budget",
            "timeline_guidance": "Next two quarters",
        },
    }
    saved = client.put("/api/v1/leads/qualification/icp", json=payload)
    assert saved.status_code == 200
    assert saved.json()["name"] == payload["name"]
    assert saved.json()["criteria"] == payload["criteria"]
    assert client.get("/api/v1/leads/qualification/icp").json() == saved.json()

    updated = client.put(
        "/api/v1/leads/qualification/icp",
        json={"name": "Revised ICP", "criteria": {"target_industries": ["Healthcare"]}},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Revised ICP"
    assert client.get("/api/v1/leads/qualification/icp").json()["criteria"] == {
        "target_industries": ["Healthcare"]
    }


def test_icp_profile_rejects_invalid_shape_and_name(client):
    wrong_criteria = client.put(
        "/api/v1/leads/qualification/icp",
        json={"name": "Valid name", "criteria": []},
    )
    assert wrong_criteria.status_code == 422
    blank_name = client.put(
        "/api/v1/leads/qualification/icp",
        json={"name": "", "criteria": {}},
    )
    assert blank_name.status_code == 422


def test_source_analytics_and_qualification_report_match_persisted_data(client):
    created = client.post(
        "/api/v1/leads",
        json={"first_name": "Converted", "email": "converted-phase4@example.com", "source": "referral"},
    )
    assert created.status_code == 201
    lead_id = created.json()["id"]
    assert client.patch(f"/api/v1/leads/{lead_id}", json={"status": "converted"}).status_code == 200

    not_converted = client.post(
        "/api/v1/leads",
        json={"first_name": "New", "email": "new-phase4@example.com", "source": "referral"},
    )
    assert not_converted.status_code == 201
    other_source = client.post(
        "/api/v1/leads",
        json={"first_name": "Inbound", "email": "inbound-phase4@example.com", "source": "inbound"},
    )
    assert other_source.status_code == 201

    summary = client.get("/api/v1/leads/analytics/summary")
    assert summary.status_code == 200
    data = summary.json()
    assert data["source_counts"] == {"referral": 2, "inbound": 1}
    referral = next(row for row in data["source_conversion"] if row["source"] == "referral")
    assert referral == {"source": "referral", "leads": 2, "converted": 1, "conversion_rate": 0.5}
    inbound = next(row for row in data["source_conversion"] if row["source"] == "inbound")
    assert inbound["conversion_rate"] == 0

    result = client.post(
        f"/api/v1/leads/{lead_id}/qualification-results",
        json={
            "model": "fixture-model", "prompt_version": "test-v1",
            "budget_score": 20, "authority_score": 20, "need_score": 20, "timeline_score": 20,
            "summary": "Evidence-backed test result", "confidence": 0.8,
        },
    )
    assert result.status_code == 201
    job = client.post(
        f"/api/v1/leads/{lead_id}/qualification-jobs",
        json={"request_id": "phase4-report-001"},
    )
    assert job.status_code == 202

    report = client.get("/api/v1/leads/analytics/qualification-report")
    assert report.status_code == 200
    aggregate = report.json()
    assert aggregate["result_count"] == 1
    assert aggregate["average_score"] == 80
    assert aggregate["average_confidence"] == 0.8
    assert aggregate["tier_counts"] == {"hot": 1}
    assert aggregate["prompt_versions"] == {"test-v1": 1}
    assert aggregate["job_outcomes"] == {"queued": 1}
    assert "no labeled evaluation dataset" in aggregate["quality_note"]


def test_empty_analytics_has_empty_source_and_qualification_counts(client):
    summary = client.get("/api/v1/leads/analytics/summary")
    assert summary.status_code == 200
    assert summary.json()["source_counts"] == {}
    assert summary.json()["source_conversion"] == []

    report = client.get("/api/v1/leads/analytics/qualification-report")
    assert report.status_code == 200
    assert report.json()["result_count"] == 0
    assert report.json()["average_score"] is None
    assert report.json()["average_confidence"] is None
