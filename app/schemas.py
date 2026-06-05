"""Pydantic schemas matching docs/prescriptions-emr-frd.md §8.3."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PetProfileResponse(BaseModel):
    pet_id: uuid.UUID
    paw_id: str
    name: str
    species: str
    breed: str | None = None
    owner_id: uuid.UUID
    owner_name: str


class PetRegisterRequest(BaseModel):
    """Clinic desk registration — new owner or link to existing owner_id."""

    owner_name: str = Field(min_length=1, max_length=120)
    owner_email: str = Field(min_length=3, max_length=255)
    owner_id: uuid.UUID | None = None
    pet_name: str = Field(min_length=1, max_length=120)
    species: str = Field(default="dog", max_length=64)
    breed: str | None = Field(default=None, max_length=120)


class EmrAccessRequestCreate(BaseModel):
    pet_id: uuid.UUID
    owner_id: uuid.UUID
    vetos_request_id: uuid.UUID
    clinic_name: str
    vet_name: str
    appointment_date: datetime | None = None
    reason: str | None = None


class EmrAccessRequestResponse(BaseModel):
    petos_request_id: uuid.UUID
    status: str
    expires_at: datetime


class EmrDiagnosis(BaseModel):
    description: str
    code: str | None = None


class EmrMedication(BaseModel):
    name: str
    dosage: str | None = None
    duration_days: int | None = None


class EmrAttachment(BaseModel):
    type: str
    label: str
    url: str | None = None


class EmrVitals(BaseModel):
    weight_kg: float | None = None
    temperature_c: float | None = None


class EmrRecordItem(BaseModel):
    record_id: uuid.UUID
    record_type: str
    date: datetime
    provider_name: str
    summary: str
    diagnoses: list[EmrDiagnosis] = Field(default_factory=list)
    medications: list[EmrMedication] = Field(default_factory=list)
    attachments: list[EmrAttachment] = Field(default_factory=list)
    vitals: EmrVitals | None = None


class EmrRecordsResponse(BaseModel):
    pet_id: uuid.UUID
    paw_id: str
    records: list[EmrRecordItem]


class VetOSBookAppointment(BaseModel):
    tenant_id: uuid.UUID
    pet_id: uuid.UUID
    owner_id: uuid.UUID
    vet_id: uuid.UUID
    scheduled_at: datetime
    duration_min: int = 30
    type: str = "routine"
    chief_complaint: str | None = None
    notes: str | None = None
