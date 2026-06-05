# petOS Dummy

Minimal stand-in for the real **petOS** product. Use it to test **VetOS** integration locally: book appointments, approve EMR access requests, and pull prescriptions — without building the full petOS mobile app.

**Not for production.** SQLite + seed data only.

---

## Quick start

```bash
cd ~/Coding/newFolder/petos
cp .env.example .env
chmod +x scripts/run.sh
./scripts/run.sh
```

| Service | URL |
|---------|-----|
| Owner UI | http://localhost:8001 |
| API docs | http://localhost:8001/docs |
| Health | http://localhost:8001/api/v1/health |

---

## Wire VetOS to this dummy

In **VetOS** `backend/.env`:

```env
PETOS_API_KEY=change-me-shared-with-vetos
PETOS_API_BASE_URL=http://localhost:8001
```

In **petOS** `.env` (same shared secret):

```env
VETOS_API_KEY=change-me-shared-with-vetos
VETOS_API_BASE_URL=http://localhost:8000
```

Start VetOS on `:8000`, petOS on `:8001`.

Full integration guide: **[docs/vetos-integration.md](docs/vetos-integration.md)**

---

## Seed pets (match VetOS tests)

| Pet | UUID | PawID |
|-----|------|-------|
| Buddy | `11111111-1111-4111-8111-111111111101` | `PAW-BUDDY1` |
| Luna | `33333333-3333-4333-8333-333333333303` | `PAW-LUNA02` |

Owner: `22222222-2222-4222-8222-222222222202` (Alex Owner)

Each pet has sample prior EMR records (vaccination, visit, lab).

---

## What this implements

### petOS exposes (VetOS calls)

| Method | Path | Auth |
|--------|------|------|
| GET | `/api/v1/pets/{pet_id}` | `X-VetOS-Api-Key` |
| POST | `/api/v1/pets/{pet_id}/emr-access-requests` | `X-VetOS-Api-Key` |
| GET | `/api/v1/pets/{pet_id}/emr-records?vetos_request_id=` | `X-VetOS-Api-Key` |

### petOS calls VetOS

| Action | VetOS endpoint |
|--------|----------------|
| Book appointment (UI) | `POST /api/v1/petos/appointments/book` |
| Owner approve/deny EMR | `POST /api/v1/petos/emr-access/approve/{vetos_request_id}` |
| View prescriptions (UI) | `GET /api/v1/petos/prescriptions/{pet_id}` |

---

## Owner UI pages

| Page | Purpose |
|------|---------|
| `/` | List pets |
| `/pets/{id}` | Prior EMR + access request history |
| `/requests` | Approve / deny pending EMR access |
| `/book` | Book a VetOS appointment |
| `/prescriptions/{pet_id}` | Pull RX list from VetOS |

---

## Tests

```bash
cd ~/Coding/newFolder/petos
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest tests/ -q
```

---

## Related docs

- [VetOS integration guide](docs/vetos-integration.md)
- [VetOS prescriptions FRD](../vetos/docs/prescriptions-emr-frd.md)
- [VetOS appointments & petOS](../vetos/docs/appointments-and-petos.md)
