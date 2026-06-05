"""Generate unique PawID values for new pets."""

from __future__ import annotations

import secrets
import string

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Pet

_ALPHABET = string.ascii_uppercase + string.digits
_PREFIX = "PAW-"


def generate_unique_paw_id(db: Session, *, max_attempts: int = 32) -> str:
    for _ in range(max_attempts):
        suffix = "".join(secrets.choice(_ALPHABET) for _ in range(6))
        paw_id = f"{_PREFIX}{suffix}"
        exists = db.scalar(select(Pet.id).where(Pet.paw_id == paw_id).limit(1))
        if exists is None:
            return paw_id
    msg = "Could not allocate a unique PawID"
    raise RuntimeError(msg)
