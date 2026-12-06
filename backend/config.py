"""
config.py — Shared runtime configuration for the Python CV engine.

Loads `../backend-express/.env` so both services share `INTERNAL_API_KEY`,
`ALERT_COOLDOWN_SECONDS`, and `SIMULATE_DETECTIONS` without duplicating secrets.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

_BACKEND_DIR = Path(__file__).resolve().parent
_EXPRESS_ENV = _BACKEND_DIR.parent / "backend-express" / ".env"
_LOCAL_ENV = _BACKEND_DIR / ".env"

# Load local overrides first (if any), then shared backend-express/.env.
if _LOCAL_ENV.is_file():
    load_dotenv(_LOCAL_ENV, override=False)
if _EXPRESS_ENV.is_file():
    load_dotenv(_EXPRESS_ENV, override=False)


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_float(raw: str | None, default: float, minimum: float = 0.0) -> float:
    try:
        return max(float(raw), minimum) if raw is not None else default
    except (TypeError, ValueError):
        return default


INTERNAL_API_KEY: str = os.getenv("INTERNAL_API_KEY", "").strip()

_express_port = os.getenv("PORT", "8000").strip() or "8000"
EXPRESS_URL: str = (
    os.getenv("EXPRESS_URL") or f"http://127.0.0.1:{_express_port}"
).strip().rstrip("/")

ALERT_COOLDOWN_SECONDS: float = _parse_float(
    os.getenv("ALERT_COOLDOWN_SECONDS"), default=60.0, minimum=0.0
)

SIMULATE_DETECTIONS: bool = _parse_bool(os.getenv("SIMULATE_DETECTIONS"), default=False)

CV_CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CV_CORS_ORIGINS", "").split(",")
    if origin.strip()
]
