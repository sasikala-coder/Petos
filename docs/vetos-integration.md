# petOS dummy ↔ VetOS integration guide

This document keeps integration context in one place so VetOS and petOS dummy stay aligned. It mirrors contracts in [VetOS prescriptions FRD](../../vetos/docs/prescriptions-emr-frd.md) §8.

---

## Architecture

```mermaid
flowchart LR
    subgraph petOS_dummy [petOS dummy :8001]
        UI[Owner UI]
        API[petOS API]
        DB[(SQLite)]
    end

    subgraph vetos [VetOS :8000]
        Clinic[Clinic dashboard]
        VAPI[VetOS API]
        PG[(PostgreSQL)]
        MG[(MongoDB EMR)]
    end

    UI --> API
    API --> DB
    UI -->|book / approve webhook| VAPI
    Clinic --> VAPI
    VAPI -->|pet profile / EMR request| API
    VAPI --> PG
    VAPI --> MG
    UI -->|pull prescriptions| VAPI
```

**Shared secret:** one API key used in both directions.

| Direction | Header | Env (caller) | Env (callee) |
|-----------|--------|--------------|--------------|
| VetOS → petOS | `X-VetOS-Api-Key` | `PETOS_API_KEY` | `VETOS_API_KEY` |
| petOS → VetOS | `X-PetOS-Api-Key` | `VETOS_API_KEY` | `PETOS_API_KEY` |

Use the **same value** in both `.env` files (e.g. `change-me-shared-with-vetos`).

---

## Local setup checklist

1. **VetOS backend** running on `http://localhost:8000`
   - Active clinic tenant + vet user (note `tenant_id`, `vet_id` UUIDs)
   - `PETOS_API_KEY` and `PETOS_API_BASE_URL=http://localhost:8001` in `backend/.env`

2. **petOS dummy** running on `http://localhost:8001` (`./scripts/run.sh` binds `0.0.0.0` so Docker can reach it)
   - `VETOS_API_KEY` matches VetOS `PETOS_API_KEY`
   - `VETOS_API_BASE_URL=http://localhost:8000`

3. **MongoDB** (optional for VetOS EMR sprint) — petOS dummy does not need MongoDB

4. Delete `petos.db` and restart petOS to re-seed if you need a clean slate

---

## Integration flows

### Flow 1 — Book appointment (petOS → VetOS)

**Goal:** Put a patient on the VetOS queue using seed pet UUIDs.

1. Open http://localhost:8001/book
2. Enter **`tenant_id`** (active VetOS clinic UUID), click **Load veterinarians**
3. Pick **`vet_id`** from the dropdown (all active vets at that clinic)
4. Select **Buddy** (`11111111-…`) or **Luna** (`33333333-…`)
4. Set `owner_id` = `22222222-2222-4222-8222-222222222202`
5. Submit → petOS calls `POST /api/v1/petos/appointments/book`

**Verify in VetOS:** `/appointments` queue shows the pet.

**List veterinarians for a clinic (petOS / integration):**

```bash
curl -s "http://localhost:8000/api/v1/petos/clinics/YOUR_TENANT_UUID/vets" \
  -H "X-PetOS-Api-Key: change-me-shared-with-vetos"
```

Response: `{ "items": [{ "id": "…", "full_name": "…", "email": "…" }, …] }` — use each `id` as `vet_id` when booking.

**Where to find `tenant_id` in VetOS:** JWT / session after clinic login (`tenantId`), or platform admin clinic list, or Postgres `tenants.id` for an **active** clinic.

**curl (petOS UI equivalent):**

```bash
curl -s -X POST "http://localhost:8000/api/v1/petos/appointments/book" \
  -H "X-PetOS-Api-Key: change-me-shared-with-vetos" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": "YOUR_TENANT_UUID",
    "pet_id": "11111111-1111-4111-8111-111111111101",
    "owner_id": "22222222-2222-4222-8222-222222222202",
    "vet_id": "YOUR_VET_UUID",
    "scheduled_at": "2026-06-01T10:00:00+00:00",
    "duration_min": 30,
    "type": "routine",
    "chief_complaint": "Checkup"
  }'
```

---

### Flow 2 — Reception pet registration & PawID lookup (VetOS → petOS)

**Goal:** Desk staff register a new pet or find an existing one by PawID before booking a walk-in.

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/pets/register` | POST | Create owner + pet; returns `pet_id`, `owner_id`, `paw_id` |
| `/api/v1/pets/by-paw/{paw_id}` | GET | Lookup profile by PawID |
| `/api/v1/pets/{pet_id}` | GET | Profile by pet UUID |

VetOS proxies these at `/api/v1/reception/pets/*` (clinic JWT).

**Register (curl):**

```bash
curl -s -X POST "http://localhost:8001/api/v1/pets/register" \
  -H "X-VetOS-Api-Key: change-me-shared-with-vetos" \
  -H "Content-Type: application/json" \
  -d '{
    "owner_name": "Alex Owner",
    "owner_email": "alex@example.com",
    "pet_name": "Milo",
    "species": "cat"
  }'
```

---

### Flow 3 — Resolve pet profile (VetOS → petOS)

**Goal:** VetOS queue shows PawID and pet name.

Clinic dashboard calls VetOS `GET /api/v1/reception/pets/{pet_id}`, which proxies:

```bash
curl -s "http://localhost:8001/api/v1/pets/11111111-1111-4111-8111-111111111101" \
  -H "X-VetOS-Api-Key: change-me-shared-with-vetos"
```

**Expected response:**

```json
{
  "pet_id": "11111111-1111-4111-8111-111111111101",
  "paw_id": "PAW-BUDDY1",
  "name": "Buddy",
  "species": "dog",
  "breed": "Golden Retriever",
  "owner_id": "22222222-2222-4222-8222-222222222202",
  "owner_name": "Alex Owner"
}
```

---

### Flow 4 — EMR access request (VetOS → petOS → owner UI → VetOS webhook)

**Goal:** Vet requests prior records; owner approves in petOS dummy; VetOS unlocks read.

| Step | Actor | Action |
|------|-------|--------|
| 1 | VetOS | `POST http://localhost:8001/api/v1/pets/{pet_id}/emr-access-requests` |
| 2 | petOS | Stores request, returns `petos_request_id` |
| 3 | Owner | Opens http://localhost:8001/requests → **Approve** |
| 4 | petOS | `POST http://localhost:8000/api/v1/petos/emr-access/approve/{vetos_request_id}` |
| 5 | VetOS | Sets `emr_access_requests.status = approved` |
| 6 | VetOS | `GET http://localhost:8001/api/v1/pets/{pet_id}/emr-records?vetos_request_id=` |

**Create request (curl):**

```bash
curl -s -X POST "http://localhost:8001/api/v1/pets/11111111-1111-4111-8111-111111111101/emr-access-requests" \
  -H "X-VetOS-Api-Key: change-me-shared-with-vetos" \
  -H "Content-Type: application/json" \
  -d '{
    "pet_id": "11111111-1111-4111-8111-111111111101",
    "owner_id": "22222222-2222-4222-8222-222222222202",
    "vetos_request_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "clinic_name": "Happy Paws Clinic",
    "vet_name": "Dr. Jane Smith",
    "appointment_date": "2026-06-01T10:00:00+00:00",
    "reason": "Review vaccination history"
  }'
```

**Fetch records (after approve):**

```bash
curl -s "http://localhost:8001/api/v1/pets/11111111-1111-4111-8111-111111111101/emr-records?vetos_request_id=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" \
  -H "X-VetOS-Api-Key: change-me-shared-with-vetos"
```

**EMR schema:** fixed format per FRD §8.3 — see [petOS API router](../app/routers/api_pets.py).

> **Note:** VetOS webhook `POST /petos/emr-access/approve/{id}` may return 404 until the prescriptions sprint implements it. petOS dummy still updates local status; approve UI succeeds either way.

---

### Flow 5 — Prescriptions (VetOS stores → petOS pulls)

**Goal:** After vet finalizes RX in VetOS, owner views them in petOS dummy.

1. Complete vet consultation flow in VetOS (when implemented)
2. Open http://localhost:8001/prescriptions/11111111-1111-4111-8111-111111111101
3. petOS calls `GET /api/v1/petos/prescriptions/{pet_id}?owner_id=…`

> **Note:** Returns 404 / empty until VetOS implements the petOS-facing prescriptions endpoint.

---

## API contract summary

### petOS dummy exposes

| Endpoint | Request body / query | Response |
|----------|---------------------|----------|
| `GET /api/v1/pets/{pet_id}` | — | `PetProfileResponse` |
| `POST /api/v1/pets/{pet_id}/emr-access-requests` | FRD §8.3 payload | `{ petos_request_id, status, expires_at }` |
| `GET /api/v1/pets/{pet_id}/emr-records` | `?vetos_request_id=` | FRD §8.3 EMR bundle |

### petOS dummy consumes (VetOS must implement)

| Endpoint | Status in VetOS today |
|----------|----------------------|
| `GET /api/v1/petos/clinics/{tenant_id}/vets` | **Implemented** |
| `POST /api/v1/petos/appointments/book` | **Implemented** |
| `POST /api/v1/petos/appointments/{id}/cancel` | **Implemented** |
| `GET /api/v1/petos/appointments/pets/{pet_id}` | **Implemented** |
| `POST /api/v1/petos/emr-access/approve/{request_id}` | **Planned** (prescriptions sprint) |
| `GET /api/v1/petos/prescriptions/{pet_id}` | **Planned** (prescriptions sprint) |

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| 401 from petOS API | `X-VetOS-Api-Key` must match petOS `VETOS_API_KEY` |
| 401 from VetOS petOS routes | `X-PetOS-Api-Key` must match VetOS `PETOS_API_KEY` |
| Book fails 404 clinic | Use an **active** tenant UUID from VetOS |
| Book fails 409 | Vet slot overlap — pick another time |
| EMR records 403 | Owner has not approved request yet |
| Prescriptions empty | VetOS prescriptions endpoint not built yet |
| Webhook silently ignored | Expected until VetOS implements approve route |

---

## Implementation notes for VetOS developers

When adding the petOS HTTP client in VetOS:

```python
# app/integrations/petos/client.py (planned)
headers = {"X-VetOS-Api-Key": settings.petos_api_key}
base = settings.petos_api_base_url  # http://localhost:8001
```

Use seed UUIDs in integration tests so both repos share the same fixtures without extra setup.

When implementing VetOS webhook handler:

```python
# POST /api/v1/petos/emr-access/approve/{request_id}
# Body: { "status": "approved"|"denied", "pet_id", "owner_id" }
# Auth: X-PetOS-Api-Key
```

---

## File map (petOS dummy)

| Path | Role |
|------|------|
| `app/routers/api_pets.py` | VetOS-facing REST API |
| `app/routers/ui.py` | Owner HTML UI |
| `app/services/vetos_client.py` | Outbound calls to VetOS |
| `app/seed.py` | Seed pets + EMR matching VetOS test IDs |
| `app/models.py` | SQLite schema |

---

## Version alignment

| Document | Purpose |
|----------|---------|
| [prescriptions-emr-frd.md](../../vetos/docs/prescriptions-emr-frd.md) | Full VetOS feature spec |
| [appointments-and-petos.md](../../vetos/docs/appointments-and-petos.md) | Appointment book/cancel (live today) |
| This file | Dummy petOS setup + cross-service flows |

Update this doc when either side changes API paths or auth headers.
