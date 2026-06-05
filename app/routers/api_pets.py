"""VetOS-facing petOS API (petOS exposes, VetOS calls)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_vetos_api_key
from app.models import EmrAccessRequest, EmrRecord, Owner, Pet
from app.schemas import (
    EmrAccessRequestCreate,
    EmrAccessRequestResponse,
    EmrDiagnosis,
    EmrMedication,
    EmrAttachment,
    EmrRecordItem,
    EmrRecordsResponse,
    EmrVitals,
    PetProfileResponse,
    PetRegisterRequest,
)
from app.services.paw_id import generate_unique_paw_id

router = APIRouter(prefix="/api/v1", tags=["petOS API"])


def _get_pet_or_404(db: Session, pet_id: uuid.UUID) -> Pet:
    pet = db.get(Pet, pet_id)
    if pet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pet not found")
    return pet


def _pet_to_profile(db: Session, pet: Pet) -> PetProfileResponse:
    owner = db.get(Owner, pet.owner_id)
    return PetProfileResponse(
        pet_id=pet.id,
        paw_id=pet.paw_id,
        name=pet.name,
        species=pet.species,
        breed=pet.breed,
        owner_id=pet.owner_id,
        owner_name=owner.name if owner else "Unknown",
    )


@router.post(
    "/pets/register",
    dependencies=[Depends(require_vetos_api_key)],
    status_code=status.HTTP_201_CREATED,
)
def register_pet(
    body: PetRegisterRequest,
    db: Session = Depends(get_db),
) -> PetProfileResponse:
    if body.owner_id is not None:
        owner = db.get(Owner, body.owner_id)
        if owner is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Owner not found",
            )
    else:
        owner = Owner(
            id=uuid.uuid4(),
            name=body.owner_name.strip(),
            email=body.owner_email.strip().lower(),
        )
        db.add(owner)
        db.flush()

    paw_id = generate_unique_paw_id(db)
    pet = Pet(
        id=uuid.uuid4(),
        owner_id=owner.id,
        paw_id=paw_id,
        name=body.pet_name.strip(),
        species=body.species.strip() or "dog",
        breed=body.breed.strip() if body.breed else None,
    )
    db.add(pet)
    db.commit()
    db.refresh(pet)
    return _pet_to_profile(db, pet)


@router.get(
    "/pets/by-paw/{paw_id}",
    dependencies=[Depends(require_vetos_api_key)],
)
def get_pet_by_paw_id(paw_id: str, db: Session = Depends(get_db)) -> PetProfileResponse:
    normalized = paw_id.strip().upper()
    pet = db.query(Pet).filter(Pet.paw_id == normalized).first()
    if pet is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pet not found")
    return _pet_to_profile(db, pet)


@router.get("/pets/{pet_id}", dependencies=[Depends(require_vetos_api_key)])
def get_pet_profile(pet_id: uuid.UUID, db: Session = Depends(get_db)) -> PetProfileResponse:
    pet = _get_pet_or_404(db, pet_id)
    return _pet_to_profile(db, pet)


@router.post(
    "/pets/{pet_id}/emr-access-requests",
    dependencies=[Depends(require_vetos_api_key)],
    status_code=status.HTTP_201_CREATED,
)
def create_emr_access_request(
    pet_id: uuid.UUID,
    body: EmrAccessRequestCreate,
    db: Session = Depends(get_db),
) -> EmrAccessRequestResponse:
    pet = _get_pet_or_404(db, pet_id)
    if body.pet_id != pet_id:
        raise HTTPException(status_code=400, detail="pet_id mismatch")
    if body.owner_id != pet.owner_id:
        raise HTTPException(status_code=400, detail="owner_id does not match pet")

    existing = (
        db.query(EmrAccessRequest)
        .filter(
            EmrAccessRequest.vetos_request_id == body.vetos_request_id,
        )
        .first()
    )
    if existing:
        return EmrAccessRequestResponse(
            petos_request_id=existing.id,
            status=existing.status,
            expires_at=existing.expires_at,
        )

    expires_at = datetime.now(UTC) + timedelta(hours=72)
    row = EmrAccessRequest(
        pet_id=pet_id,
        owner_id=body.owner_id,
        vetos_request_id=body.vetos_request_id,
        clinic_name=body.clinic_name,
        vet_name=body.vet_name,
        appointment_date=body.appointment_date,
        reason=body.reason,
        status="pending",
        expires_at=expires_at,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return EmrAccessRequestResponse(
        petos_request_id=row.id,
        status=row.status,
        expires_at=row.expires_at,
    )


@router.get(
    "/pets/{pet_id}/emr-records",
    dependencies=[Depends(require_vetos_api_key)],
)
def get_emr_records(
    pet_id: uuid.UUID,
    vetos_request_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> EmrRecordsResponse:
    pet = _get_pet_or_404(db, pet_id)
    req = (
        db.query(EmrAccessRequest)
        .filter(EmrAccessRequest.vetos_request_id == vetos_request_id)
        .first()
    )
    if req is None:
        raise HTTPException(status_code=404, detail="Access request not found")
    if req.pet_id != pet_id:
        raise HTTPException(status_code=400, detail="Request does not match pet")
    if req.status != "approved":
        raise HTTPException(status_code=403, detail="EMR access not approved")

    records = (
        db.query(EmrRecord)
        .filter(EmrRecord.pet_id == pet_id)
        .order_by(EmrRecord.date.desc())
        .all()
    )
    items = [
        EmrRecordItem(
            record_id=r.id,
            record_type=r.record_type,
            date=r.date,
            provider_name=r.provider_name,
            summary=r.summary,
            diagnoses=[EmrDiagnosis(**d) for d in (r.diagnoses or [])],
            medications=[EmrMedication(**m) for m in (r.medications or [])],
            attachments=[EmrAttachment(**a) for a in (r.attachments or [])],
            vitals=EmrVitals(**r.vitals) if r.vitals else None,
        )
        for r in records
    ]
    return EmrRecordsResponse(pet_id=pet.id, paw_id=pet.paw_id, records=items)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "petos-dummy"}
