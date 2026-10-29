from datetime import datetime, timezone
import httpx
from app.core.config import settings

class HubSpotNotConfigured(RuntimeError):
    pass

class HubSpotAPIError(RuntimeError):
    pass

class HubSpotClient:
    def __init__(self, token: str | None = None, base_url: str = "https://api.hubapi.com"):
        self.token = token or settings.HUBSPOT_ACCESS_TOKEN
        self.base_url = base_url.rstrip("/")
        if not self.token:
            raise HubSpotNotConfigured("HUBSPOT_ACCESS_TOKEN is not configured.")

    def _request(self, method: str, path: str, **kwargs):
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        try:
            response = httpx.request(method, f"{self.base_url}{path}", headers=headers, timeout=20.0, **kwargs)
        except httpx.HTTPError as exc:
            raise HubSpotAPIError(f"HubSpot network error: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            # Do not persist response bodies: they can contain contact data.
            raise HubSpotAPIError(f"HubSpot returned HTTP {response.status_code}.")
        if not response.content:
            return {}
        try:
            data = response.json()
        except (ValueError, TypeError) as exc:
            raise HubSpotAPIError("HubSpot returned an invalid JSON response.") from exc
        if not isinstance(data, dict):
            raise HubSpotAPIError("HubSpot returned an invalid response shape.")
        return data

    @staticmethod
    def _contact_id(response: dict) -> str:
        contact_id = response.get("id")
        if not isinstance(contact_id, str) or not contact_id.strip():
            raise HubSpotAPIError("HubSpot response did not include a contact ID.")
        return contact_id

    def upsert_contact(self, properties: dict, existing_contact_id: str | None = None) -> str:
        if existing_contact_id:
            result = self._request("PATCH", f"/crm/v3/objects/contacts/{existing_contact_id}", json={"properties": properties})
            return self._contact_id(result)
        email = properties.get("email")
        if email:
            found = self._request("POST", "/crm/v3/objects/contacts/search", json={
                "filterGroups": [{"filters": [{"propertyName": "email", "operator": "EQ", "value": email}]}],
                "properties": ["email"], "limit": 2
            })
            results = found.get("results")
            if not isinstance(results, list):
                raise HubSpotAPIError("HubSpot search returned an invalid response shape.")
            if results:
                # Exact email match; patch the existing contact rather than create a duplicate.
                if not isinstance(results[0], dict):
                    raise HubSpotAPIError("HubSpot search returned an invalid contact.")
                contact_id = self._contact_id(results[0])
                self._request("PATCH", f"/crm/v3/objects/contacts/{contact_id}", json={"properties": properties})
                return contact_id
        result = self._request("POST", "/crm/v3/objects/contacts", json={"properties": properties})
        return self._contact_id(result)

def lead_to_hubspot_properties(lead) -> dict[str, str]:
    mapping = {
        "email": lead.email,
        "firstname": lead.first_name,
        "lastname": lead.last_name,
        "company": lead.company,
        "jobtitle": lead.job_title,
        "phone": lead.phone,
        "website": lead.website,
    }
    return {key: str(value).strip() for key, value in mapping.items() if value is not None and str(value).strip()}
