
def test_create_lead(client):
    response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Test",
            "last_name": "Lead",
            "email": "test.lead@example.com",
            "company": "Example Inc",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "test.lead@example.com"
    assert data["first_name"] == "Test"
    assert data["id"]


def test_create_lead_rejects_invalid_email(client):
    response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Test",
            "email": "not-an-email",
        },
    )

    assert response.status_code == 422


def test_create_lead_rejects_duplicate_email(client):
    payload = {
        "first_name": "Test",
        "email": "duplicate@example.com",
    }

    first_response = client.post("/api/v1/leads", json=payload)
    second_response = client.post("/api/v1/leads", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_list_leads_returns_empty_list(client):
    response = client.get("/api/v1/leads")

    assert response.status_code == 200
    assert response.json() == []


def test_list_leads_returns_created_lead(client):
    client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alice",
            "email": "alice@example.com",
        },
    )

    response = client.get("/api/v1/leads")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["email"] == "alice@example.com"


def test_list_leads_rejects_invalid_limit(client):
    response = client.get("/api/v1/leads?limit=101")

    assert response.status_code == 422


def test_list_leads_rejects_invalid_status(client):
    response = client.get("/api/v1/leads?status=invalid")

    assert response.status_code == 422


def test_get_lead_by_id(client):
    create_response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alice",
            "email": "alice.detail@example.com",
        },
    )

    assert create_response.status_code == 201
    lead_id = create_response.json()["id"]

    response = client.get(f"/api/v1/leads/{lead_id}")

    assert response.status_code == 200
    assert response.json()["id"] == lead_id
    assert response.json()["email"] == "alice.detail@example.com"


def test_get_lead_returns_404_for_unknown_id(client):
    response = client.get(
        "/api/v1/leads/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Lead not found."


def test_get_lead_rejects_invalid_uuid(client):
    response = client.get("/api/v1/leads/not-a-uuid")

    assert response.status_code == 422


def test_update_lead_company(client):
    create_response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alice",
            "email": "alice.update@example.com",
            "company": "Old Company",
        },
    )
    lead_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/leads/{lead_id}",
        json={"company": "New Company", "status": "contacted"},
    )

    assert response.status_code == 200
    assert response.json()["company"] == "New Company"
    assert response.json()["status"] == "contacted"


def test_update_lead_returns_404_for_unknown_id(client):
    response = client.patch(
        "/api/v1/leads/00000000-0000-0000-0000-000000000001",
        json={"company": "Example"},
    )

    assert response.status_code == 404


def test_update_lead_rejects_invalid_status(client):
    create_response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alice",
            "email": "alice.status@example.com",
        },
    )
    lead_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/leads/{lead_id}",
        json={"status": "invalid"},
    )

    assert response.status_code == 422


def test_update_lead_rejects_duplicate_email(client):
    first = client.post(
        "/api/v1/leads",
        json={"first_name": "Alice", "email": "alice.one@example.com"},
    )
    second = client.post(
        "/api/v1/leads",
        json={"first_name": "Bob", "email": "bob.two@example.com"},
    )

    response = client.patch(
        f"/api/v1/leads/{second.json()['id']}",
        json={"email": "alice.one@example.com"},
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert response.status_code == 409

def test_analytics_summary_returns_empty_database_stats(client):
    response = client.get("/api/v1/leads/analytics/summary")

    assert response.status_code == 200
    data = response.json()

    assert data["total_leads"] == 0
    assert data["status_counts"] == {}
    assert data["tier_counts"] == {}
    assert data["scored_leads"] == 0
    assert data["average_score"] is None
    assert data["trend_days"] == 30
    assert len(data["creation_trend"]) == 30
    assert all(day["count"] == 0 for day in data["creation_trend"])


def test_analytics_summary_counts_all_leads(client):
    client.post(
        "/api/v1/leads",
        json={
            "first_name": "Alice",
            "email": "alice.analytics@example.com",
        },
    )
    client.post(
        "/api/v1/leads",
        json={
            "first_name": "Bob",
            "email": "bob.analytics@example.com",
        },
    )

    response = client.get("/api/v1/leads/analytics/summary")

    assert response.status_code == 200
    data = response.json()

    assert data["total_leads"] == 2
    assert data["status_counts"]["new"] == 2
    assert sum(day["count"] for day in data["creation_trend"]) == 2