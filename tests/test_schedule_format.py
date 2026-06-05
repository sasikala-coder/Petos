"""Tests for clinic-local datetime conversion."""

from __future__ import annotations

import pytest

from app.services.schedule_format import (
    datetime_local_to_utc_iso,
    utc_iso_to_datetime_local,
)


def test_datetime_local_ist_to_utc() -> None:
    # 3pm IST on a weekday → 09:30 UTC
    iso = datetime_local_to_utc_iso("2026-06-04T15:00", "Asia/Kolkata")
    assert iso.startswith("2026-06-04T09:30:00")


def test_round_trip_datetime_local() -> None:
    local = "2026-06-04T10:00"
    utc = datetime_local_to_utc_iso(local, "Asia/Kolkata")
    assert utc_iso_to_datetime_local(utc, "Asia/Kolkata") == local


def test_empty_raises() -> None:
    with pytest.raises(ValueError, match="required"):
        datetime_local_to_utc_iso("", "Asia/Kolkata")
