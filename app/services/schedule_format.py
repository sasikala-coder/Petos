"""Convert HTML datetime-local values to VetOS UTC instants."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


def datetime_local_to_utc_iso(local_value: str, clinic_timezone: str) -> str:
    """
    Interpret ``datetime-local`` input as wall time in the clinic timezone.

    VetOS stores ``scheduled_at`` as timezone-aware UTC; treating local picks as
    UTC (+00:00) causes 400 ``APPOINTMENT_OUTSIDE_CLINIC_HOURS`` for IST clinics.
    """
    raw = local_value.strip()
    if not raw:
        raise ValueError("Appointment date and time are required")
    if "T" not in raw:
        raise ValueError("Appointment date and time must include date and time")

    # datetime-local: YYYY-MM-DDTHH:MM (optional :SS); strip any mistaken offset
    naive_str = raw.replace("Z", "")
    if "+" in naive_str:
        naive_str = naive_str.split("+", 1)[0]
    naive_str = naive_str[:19] if len(naive_str) >= 19 else naive_str[:16]

    naive = datetime.fromisoformat(naive_str)
    clinic_tz = ZoneInfo(clinic_timezone)
    local_aware = naive.replace(tzinfo=clinic_tz)
    utc = local_aware.astimezone(ZoneInfo("UTC"))
    return utc.isoformat().replace("+00:00", "Z")


def utc_iso_to_datetime_local(utc_iso: str, clinic_timezone: str) -> str:
    """Format a UTC ISO instant for repopulating ``datetime-local`` inputs."""
    raw = utc_iso.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    instant = datetime.fromisoformat(raw)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=ZoneInfo("UTC"))
    local = instant.astimezone(ZoneInfo(clinic_timezone))
    return local.strftime("%Y-%m-%dT%H:%M")
