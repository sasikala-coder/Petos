"""HTTP client for petOS → VetOS server-to-server calls."""

from __future__ import annotations

import uuid
from typing import Any

import httpx

from app.config import get_settings


class VetOSClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.vetos_api_base_url.rstrip("/")
        self.headers = {
            "X-PetOS-Api-Key": settings.vetos_api_key,
            "Content-Type": "application/json",
        }

    def get_clinic(self, tenant_id: uuid.UUID) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            res = client.get(
                f"{self.base_url}/api/v1/petos/clinics/{tenant_id}",
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def list_clinic_vets(self, tenant_id: uuid.UUID) -> list[dict[str, Any]]:
        return self.get_clinic(tenant_id).get("vets", [])

    def book_appointment(self, payload: dict[str, Any]) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/petos/appointments/book",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def cancel_appointment(
        self, appointment_id: uuid.UUID, payload: dict[str, Any]
    ) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/petos/appointments/{appointment_id}/cancel",
                json=payload,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def list_appointments(
        self, pet_id: uuid.UUID, tenant_id: uuid.UUID, owner_id: uuid.UUID | None = None
    ) -> dict[str, Any]:
        params: dict[str, str] = {"tenant_id": str(tenant_id)}
        if owner_id:
            params["owner_id"] = str(owner_id)
        with httpx.Client(timeout=15.0) as client:
            res = client.get(
                f"{self.base_url}/api/v1/petos/appointments/pets/{pet_id}",
                params=params,
                headers=self.headers,
            )
            res.raise_for_status()
            return res.json()

    def notify_emr_access_decision(
        self,
        vetos_request_id: uuid.UUID,
        *,
        status: str,
        pet_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> dict[str, Any] | None:
        """Call VetOS webhook when owner approves or denies EMR access."""
        payload = {
            "status": status,
            "pet_id": str(pet_id),
            "owner_id": str(owner_id),
        }
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                f"{self.base_url}/api/v1/petos/emr-access/approve/{vetos_request_id}",
                json=payload,
                headers=self.headers,
            )
            if res.status_code == 404:
                return None
            res.raise_for_status()
            return res.json()

    def list_prescriptions(
        self, pet_id: uuid.UUID, owner_id: uuid.UUID
    ) -> dict[str, Any] | None:
        with httpx.Client(timeout=15.0) as client:
            res = client.get(
                f"{self.base_url}/api/v1/petos/prescriptions/{pet_id}",
                params={"owner_id": str(owner_id)},
                headers=self.headers,
            )
            if res.status_code == 404:
                return None
            res.raise_for_status()
            return res.json()

    @staticmethod
    def format_booking_error(exc: Exception) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            try:
                body = exc.response.json()
                detail = body.get("detail", exc.response.text)
                code = body.get("code")
                if code:
                    return f"{detail} ({code})"
                return str(detail)
            except Exception:
                return f"HTTP {exc.response.status_code}: {exc.response.text}"
        return str(exc)
