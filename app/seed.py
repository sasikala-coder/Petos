"""Seed data aligned with VetOS test fixtures."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import EmrAccessRequest, EmrRecord, Owner, Pet

# Same IDs as backend/tests/appointments/test_petos.py
OWNER_ID = uuid.UUID("22222222-2222-4222-8222-222222222202")
PET_BUDDY_ID = uuid.UUID("11111111-1111-4111-8111-111111111101")
PET_LUNA_ID = uuid.UUID("33333333-3333-4333-8333-333333333303")


def seed_database(db: Session) -> None:
    if db.query(Pet).first() is not None:
        return

    owner = Owner(
        id=OWNER_ID,
        name="Alex Owner",
        email="alex.owner@example.com",
    )
    buddy = Pet(
        id=PET_BUDDY_ID,
        owner_id=OWNER_ID,
        paw_id="PAW-BUDDY1",
        name="Buddy",
        species="dog",
        breed="Golden Retriever",
    )
    luna = Pet(
        id=PET_LUNA_ID,
        owner_id=OWNER_ID,
        paw_id="PAW-LUNA02",
        name="Luna",
        species="cat",
        breed="Domestic Shorthair",
    )
    db.add_all([owner, buddy, luna])

    now = datetime.now(UTC)
    db.add_all(
        [
            EmrRecord(
                pet_id=PET_BUDDY_ID,
                record_type="vaccination",
                date=now - timedelta(days=180),
                provider_name="City Vet Clinic",
                summary="Rabies booster — no adverse reaction",
                diagnoses=[{"description": "Healthy", "code": None}],
                medications=[],
                attachments=[],
                vitals={"weight_kg": 28.5, "temperature_c": 38.4},
            ),
            EmrRecord(
                pet_id=PET_BUDDY_ID,
                record_type="visit",
                date=now - timedelta(days=90),
                provider_name="Happy Paws Clinic",
                summary="Annual checkup — mild ear infection",
                diagnoses=[{"description": "Otitis externa", "code": None}],
                medications=[
                    {"name": "Ear drops", "dosage": "2 drops", "duration_days": 7}
                ],
                attachments=[],
                vitals={"weight_kg": 29.0, "temperature_c": 38.6},
            ),
            EmrRecord(
                pet_id=PET_LUNA_ID,
                record_type="lab_result",
                date=now - timedelta(days=30),
                provider_name="LabCare Diagnostics",
                summary="CBC within normal limits",
                diagnoses=[{"description": "Healthy", "code": None}],
                medications=[],
                attachments=[{"type": "lab_result", "label": "CBC", "url": None}],
                vitals={"weight_kg": 4.2, "temperature_c": 38.1},
            ),
        ]
    )
    db.commit()


def list_pending_requests(db: Session) -> list[EmrAccessRequest]:
    return (
        db.query(EmrAccessRequest)
        .filter(EmrAccessRequest.status == "pending")
        .order_by(EmrAccessRequest.created_at.desc())
        .all()
    )
