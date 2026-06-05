"""Simple owner-facing HTML UI."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import EmrAccessRequest, Pet
from app.seed import list_pending_requests
from app.services.schedule_format import datetime_local_to_utc_iso
from app.services.vetos_client import VetOSClient

router = APIRouter(tags=["UI"])
templates = Jinja2Templates(directory="app/templates")
templates.env.filters["tojson"] = lambda value, indent=0: json.dumps(
    value, indent=indent, default=str
)

DEFAULT_TIMEZONE = "Asia/Kolkata"


def _load_clinic_booking_context(
    tenant_id: str,
) -> tuple[list[dict], str, dict | None, str | None]:
    """Return vets, clinic timezone, hours summary, and optional error."""
    tid = tenant_id.strip()
    if not tid:
        return [], DEFAULT_TIMEZONE, None, None
    try:
        parsed = uuid.UUID(tid)
    except ValueError:
        return [], DEFAULT_TIMEZONE, None, "tenant_id must be a valid UUID"
    client = VetOSClient()
    try:
        clinic = client.get_clinic(parsed)
        vets = clinic.get("vets", [])
        timezone = clinic.get("timezone") or DEFAULT_TIMEZONE
        hours = clinic.get("hours_summary")
        return vets, timezone, hours, None
    except Exception as exc:
        return [], DEFAULT_TIMEZONE, None, str(exc)


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    pets = db.query(Pet).options(joinedload(Pet.owner)).order_by(Pet.name).all()
    pending = list_pending_requests(db)
    return templates.TemplateResponse(
        request,
        "index.html",
        {"pets": pets, "pending_count": len(pending)},
    )


@router.get("/pets/{pet_id}", response_class=HTMLResponse)
def pet_detail(
    request: Request, pet_id: uuid.UUID, db: Session = Depends(get_db)
) -> HTMLResponse:
    pet = (
        db.query(Pet)
        .options(joinedload(Pet.owner), joinedload(Pet.emr_records))
        .filter(Pet.id == pet_id)
        .first()
    )
    if pet is None:
        return RedirectResponse("/", status_code=302)
    requests = (
        db.query(EmrAccessRequest)
        .filter(EmrAccessRequest.pet_id == pet_id)
        .order_by(EmrAccessRequest.created_at.desc())
        .limit(10)
        .all()
    )
    return templates.TemplateResponse(
        request,
        "pet.html",
        {"pet": pet, "requests": requests},
    )


@router.get("/requests", response_class=HTMLResponse)
def access_requests(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    pending = (
        db.query(EmrAccessRequest)
        .options(joinedload(EmrAccessRequest.pet))
        .filter(EmrAccessRequest.status == "pending")
        .order_by(EmrAccessRequest.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request,
        "requests.html",
        {"pending": pending},
    )


@router.post("/requests/{request_id}/decide")
def decide_access_request(
    request_id: uuid.UUID,
    decision: str = Form(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    row = db.get(EmrAccessRequest, request_id)
    if row is None or row.status != "pending":
        return RedirectResponse("/requests", status_code=303)

    decision_norm = decision.lower()
    if decision_norm not in {"approved", "denied"}:
        return RedirectResponse("/requests", status_code=303)

    row.status = decision_norm
    row.responded_at = datetime.now(UTC)
    db.commit()

    client = VetOSClient()
    try:
        client.notify_emr_access_decision(
            row.vetos_request_id,
            status=decision_norm,
            pet_id=row.pet_id,
            owner_id=row.owner_id,
        )
    except Exception:
        pass  # VetOS webhook may not exist yet during early integration

    return RedirectResponse("/requests", status_code=303)


@router.get("/book", response_class=HTMLResponse)
def book_form(
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = "",
) -> HTMLResponse:
    pets = db.query(Pet).order_by(Pet.name).all()
    vets, timezone, hours, vets_error = _load_clinic_booking_context(tenant_id)
    return templates.TemplateResponse(
        request,
        "book.html",
        {
            "pets": pets,
            "result": None,
            "error": None,
            "vets": vets,
            "vets_error": vets_error,
            "clinic_timezone": timezone,
            "hours_summary": hours,
            "form": {"tenant_id": tenant_id.strip()} if tenant_id.strip() else None,
        },
    )


@router.post("/book", response_class=HTMLResponse)
def book_submit(
    request: Request,
    db: Session = Depends(get_db),
    tenant_id: str = Form(...),
    vet_id: str = Form(...),
    pet_id: str = Form(...),
    owner_id: str = Form(...),
    scheduled_at: str = Form(...),
    clinic_timezone: str = Form(DEFAULT_TIMEZONE),
    chief_complaint: str = Form("Checkup via petOS dummy"),
) -> HTMLResponse:
    pets = db.query(Pet).order_by(Pet.name).all()
    vets, timezone, hours, vets_error = _load_clinic_booking_context(tenant_id)
    tz = (clinic_timezone or timezone or DEFAULT_TIMEZONE).strip()

    form_display = {
        "tenant_id": tenant_id.strip(),
        "vet_id": vet_id.strip(),
        "pet_id": pet_id.strip(),
        "owner_id": owner_id.strip(),
        "scheduled_at": scheduled_at.strip(),
        "chief_complaint": chief_complaint,
    }

    error: str | None = None
    result = None
    try:
        scheduled_utc = datetime_local_to_utc_iso(scheduled_at, tz)
        payload = {
            "tenant_id": tenant_id.strip(),
            "vet_id": vet_id.strip(),
            "pet_id": pet_id.strip(),
            "owner_id": owner_id.strip(),
            "scheduled_at": scheduled_utc,
            "duration_min": 30,
            "type": "routine",
            "chief_complaint": chief_complaint,
        }
        client = VetOSClient()
        result = client.book_appointment(payload)
    except Exception as exc:
        error = VetOSClient.format_booking_error(exc)

    return templates.TemplateResponse(
        request,
        "book.html",
        {
            "pets": pets,
            "result": result,
            "error": error,
            "form": form_display,
            "vets": vets,
            "vets_error": vets_error,
            "clinic_timezone": tz,
            "hours_summary": hours,
        },
    )


@router.get("/prescriptions/{pet_id}", response_class=HTMLResponse)
def view_prescriptions(
    request: Request, pet_id: uuid.UUID, db: Session = Depends(get_db)
) -> HTMLResponse:
    pet = db.get(Pet, pet_id)
    if pet is None:
        return RedirectResponse("/", status_code=302)
    client = VetOSClient()
    data = None
    error = None
    try:
        data = client.list_prescriptions(pet.id, pet.owner_id)
    except Exception as exc:
        error = str(exc)
    return templates.TemplateResponse(
        request,
        "prescriptions.html",
        {"pet": pet, "data": data, "error": error},
    )
