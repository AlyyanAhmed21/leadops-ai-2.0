
def create_test_lead(client, email="activity.test@example.com"):
    response = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Test",
            "email": email,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_lead_creation_records_activity(client):
    lead = create_test_lead(client)

    response = client.get(
        f"/api/v1/leads/{lead['id']}/activities"
    )

    assert response.status_code == 200
    activities = response.json()
    assert len(activities) == 1
    assert activities[0]["type"] == "lead_created"


def test_create_manual_call_activity(client):
    lead = create_test_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead['id']}/activities",
        json={
            "type": "call",
            "description": "Discussed requirements with the prospect.",
            "metadata_json": {"duration_minutes": 10},
        },
    )

    assert response.status_code == 201
    activity = response.json()
    assert activity["type"] == "call"
    assert activity["lead_id"] == lead["id"]
    assert activity["metadata_json"]["duration_minutes"] == 10


def test_status_change_records_activity(client):
    lead = create_test_lead(client)

    response = client.patch(
        f"/api/v1/leads/{lead['id']}",
        json={"status": "contacted"},
    )

    assert response.status_code == 200

    history = client.get(
        f"/api/v1/leads/{lead['id']}/activities"
    )
    activities = history.json()

    status_events = [
        activity for activity in activities
        if activity["type"] == "status_changed"
    ]

    assert len(status_events) == 1
    assert "new" in status_events[0]["description"]
    assert "contacted" in status_events[0]["description"]


def test_repeating_same_status_does_not_record_another_event(client):
    lead = create_test_lead(client)

    for _ in range(2):
        response = client.patch(
            f"/api/v1/leads/{lead['id']}",
            json={"status": "contacted"},
        )
        assert response.status_code == 200

    history = client.get(
        f"/api/v1/leads/{lead['id']}/activities"
    )
    status_events = [
        activity for activity in history.json()
        if activity["type"] == "status_changed"
    ]

    assert len(status_events) == 1


def test_activity_endpoints_return_404_for_unknown_lead(client):
    lead_id = "00000000-0000-0000-0000-000000000001"

    create_response = client.post(
        f"/api/v1/leads/{lead_id}/activities",
        json={
            "type": "note",
            "description": "This lead does not exist.",
        },
    )
    list_response = client.get(
        f"/api/v1/leads/{lead_id}/activities"
    )

    assert create_response.status_code == 404
    assert list_response.status_code == 404


def test_manual_activity_rejects_system_event_type(client):
    lead = create_test_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead['id']}/activities",
        json={
            "type": "lead_created",
            "description": "Attempt to submit a system event manually.",
        },
    )

    assert response.status_code == 422
