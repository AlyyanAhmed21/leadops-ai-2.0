from types import SimpleNamespace
import pytest
from app.services.hubspot import HubSpotClient, HubSpotNotConfigured, lead_to_hubspot_properties

def test_hubspot_requires_token(monkeypatch):
    from app.core import config
    monkeypatch.setattr(config.settings, "HUBSPOT_ACCESS_TOKEN", None)
    with pytest.raises(HubSpotNotConfigured):
        HubSpotClient()

def test_lead_mapping_omits_empty_values():
    lead = SimpleNamespace(email=" person@example.com ", first_name="Alex", last_name=None, company="Example", job_title=None, phone="", website=None)
    assert lead_to_hubspot_properties(lead) == {"email": "person@example.com", "firstname": "Alex", "company": "Example"}

def test_upsert_updates_existing_contact(monkeypatch):
    client = HubSpotClient(token="test-token", base_url="https://example.test")
    calls = []
    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return SimpleNamespace(status_code=200, content=b'{"id":"123"}', json=lambda: {"id":"123"})
    monkeypatch.setattr("app.services.hubspot.httpx.request", fake_request)
    assert client.upsert_contact({"email":"person@example.com"}, "123") == "123"
    assert calls[0][0] == "PATCH"
    assert calls[0][1].endswith("/crm/v3/objects/contacts/123")


def test_request_rejects_invalid_json_without_exposing_body(monkeypatch):
    from app.services.hubspot import HubSpotAPIError

    client = HubSpotClient(token="test-token", base_url="https://example.test")
    response = SimpleNamespace(status_code=200, content=b"private response body")
    response.json = lambda: (_ for _ in ()).throw(ValueError("decode failed"))
    monkeypatch.setattr("app.services.hubspot.httpx.request", lambda *args, **kwargs: response)

    with pytest.raises(HubSpotAPIError, match="invalid JSON") as error:
        client._request("GET", "/test")
    assert "private response body" not in str(error.value)


def test_upsert_rejects_missing_contact_id(monkeypatch):
    from app.services.hubspot import HubSpotAPIError

    client = HubSpotClient(token="test-token", base_url="https://example.test")
    responses = iter(({"results": []}, {}))
    monkeypatch.setattr(client, "_request", lambda *args, **kwargs: next(responses))

    with pytest.raises(HubSpotAPIError, match="contact ID"):
        client.upsert_contact({"email": "person@example.com"})



def test_upsert_exact_email_match_updates_without_creating(monkeypatch):
    client = HubSpotClient(token="test-token", base_url="https://example.test")
    calls = []

    def fake_request(method, path, **kwargs):
        calls.append((method, path))
        if path.endswith("/search"):
            return {"results": [{"id": "existing-123"}]}
        return {"id": "existing-123"}

    monkeypatch.setattr(client, "_request", fake_request)

    assert client.upsert_contact({"email": "person@example.com"}) == "existing-123"
    assert [method for method, _ in calls] == ["POST", "PATCH"]
    assert calls[-1][1].endswith("/existing-123")


def test_sync_without_credentials_records_pending_state(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "HUBSPOT_ACCESS_TOKEN", None)
    created = client.post(
        "/api/v1/leads",
        json={"first_name": "Preview", "email": "missing-token@example.com"},
    )
    lead_id = created.json()["id"]

    response = client.post(f"/api/v1/integrations/hubspot/leads/{lead_id}/sync")
    status_response = client.get(f"/api/v1/integrations/hubspot/leads/{lead_id}")

    assert response.status_code == 503
    assert status_response.json()["status"] == "pending"
    assert "HUBSPOT_ACCESS_TOKEN" in status_response.json()["last_error"]


def test_sync_api_error_records_safe_failure(client, monkeypatch):
    from app.services.hubspot import HubSpotAPIError

    class RateLimitedClient:
        def upsert_contact(self, properties, existing_contact_id=None):
            raise HubSpotAPIError("HubSpot returned HTTP 429.")

    monkeypatch.setattr("app.api.v1.integrations.HubSpotClient", RateLimitedClient)
    created = client.post(
        "/api/v1/leads",
        json={"first_name": "Preview", "email": "rate-limit@example.com"},
    )
    lead_id = created.json()["id"]

    response = client.post(f"/api/v1/integrations/hubspot/leads/{lead_id}/sync")
    status_response = client.get(f"/api/v1/integrations/hubspot/leads/{lead_id}")

    assert response.status_code == 502
    assert "rate-limit@example.com" not in response.text
    assert status_response.json()["status"] == "failed"
    assert status_response.json()["last_error"] == "HubSpot returned HTTP 429."


def test_repeated_sync_reuses_persisted_contact_mapping(client, monkeypatch):
    contact_ids = []

    class SuccessfulClient:
        def upsert_contact(self, properties, existing_contact_id=None):
            contact_ids.append(existing_contact_id)
            return existing_contact_id or "contact-123"

    monkeypatch.setattr("app.api.v1.integrations.HubSpotClient", SuccessfulClient)
    created = client.post(
        "/api/v1/leads",
        json={"first_name": "Preview", "email": "repeat-sync@example.com"},
    )
    lead_id = created.json()["id"]

    first = client.post(f"/api/v1/integrations/hubspot/leads/{lead_id}/sync")
    second = client.post(f"/api/v1/integrations/hubspot/leads/{lead_id}/sync")

    assert first.status_code == 200
    assert second.status_code == 200
    assert contact_ids == [None, "contact-123"]
