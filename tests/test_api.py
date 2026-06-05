"""API tests for petOS dummy."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.seed import OWNER_ID, PET_BUDDY_ID

API_KEY = {"X-VetOS-Api-Key": "change-me-shared-with-vetos"}


def test_health(client: TestClient) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["service"] == "petos-dummy"


def test_get_pet_profile(client: TestClient) -> None:
    res = client.get(f"/api/v1/pets/{PET_BUDDY_ID}", headers=API_KEY)
    assert res.status_code == 200
    data = res.json()
    assert data["paw_id"] == "PAW-BUDDY1"
    assert data["name"] == "Buddy"
    assert data["owner_id"] == str(OWNER_ID)


def test_get_pet_requires_api_key(client: TestClient) -> None:
    res = client.get(f"/api/v1/pets/{PET_BUDDY_ID}")
    assert res.status_code == 401


def test_emr_access_and_records_flow(client: TestClient) -> None:
    vetos_request_id = uuid.uuid4()
    create = client.post(
        f"/api/v1/pets/{PET_BUDDY_ID}/emr-access-requests",
        headers=API_KEY,
        json={
            "pet_id": str(PET_BUDDY_ID),
            "owner_id": str(OWNER_ID),
            "vetos_request_id": str(vetos_request_id),
            "clinic_name": "Test Clinic",
            "vet_name": "Dr. Test",
            "reason": "Integration test",
        },
    )
    assert create.status_code == 201
    petos_request_id = create.json()["petos_request_id"]

    blocked = client.get(
        f"/api/v1/pets/{PET_BUDDY_ID}/emr-records",
        params={"vetos_request_id": str(vetos_request_id)},
        headers=API_KEY,
    )
    assert blocked.status_code == 403

    decide = client.post(
        f"/requests/{petos_request_id}/decide",
        data={"decision": "approved"},
        follow_redirects=False,
    )
    assert decide.status_code == 303

    records = client.get(
        f"/api/v1/pets/{PET_BUDDY_ID}/emr-records",
        params={"vetos_request_id": str(vetos_request_id)},
        headers=API_KEY,
    )
    assert records.status_code == 200
    body = records.json()
    assert body["paw_id"] == "PAW-BUDDY1"
    assert len(body["records"]) >= 1


def test_register_pet_creates_owner_and_paw_id(client: TestClient) -> None:
    res = client.post(
        "/api/v1/pets/register",
        headers=API_KEY,
        json={
            "owner_name": "Walk-in Owner",
            "owner_email": "walkin@example.com",
            "pet_name": "Milo",
            "species": "cat",
            "breed": "Domestic",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Milo"
    assert data["species"] == "cat"
    assert data["paw_id"].startswith("PAW-")
    assert len(data["paw_id"]) == len("PAW-XXXXXX")


def test_get_pet_by_paw_id(client: TestClient) -> None:
    res = client.get("/api/v1/pets/by-paw/PAW-BUDDY1", headers=API_KEY)
    assert res.status_code == 200
    assert res.json()["pet_id"] == str(PET_BUDDY_ID)


def test_get_pet_by_paw_id_not_found(client: TestClient) -> None:
    res = client.get("/api/v1/pets/by-paw/PAW-NONE99", headers=API_KEY)
    assert res.status_code == 404


def test_home_ui(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "Buddy" in res.text
