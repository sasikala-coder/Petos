"""Auth dependency for VetOS → petOS API calls."""

from fastapi import Header, HTTPException, status

from app.config import get_settings


def require_vetos_api_key(x_vetos_api_key: str | None = Header(default=None)) -> None:
    expected = get_settings().vetos_api_key
    if not x_vetos_api_key or x_vetos_api_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-VetOS-Api-Key",
        )
