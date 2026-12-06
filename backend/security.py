"""
security.py — Credential masking and constant-time comparison helpers.
"""

from __future__ import annotations

import hmac
import re
from typing import Optional
from urllib.parse import urlsplit, urlunsplit

# Matches credentials inside URLs such as rtsp://user:pass@host:554/stream
_URL_CREDS_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/@\s]+)@")


def safe_equal(a: Optional[str], b: Optional[str]) -> bool:
    """
    Constant-time string comparison.
    Returns False if either value is missing or empty.
    """
    if not isinstance(a, str) or not isinstance(b, str) or not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def mask_url(url: str) -> str:
    """
    Redact embedded username/password from a stream URL before logging or
    returning it in API responses.
    """
    if not isinstance(url, str) or not url:
        return ""
    try:
        parts = urlsplit(url)
        if parts.username is not None or parts.password is not None:
            host = parts.hostname or ""
            if ":" in host and not host.startswith("["):
                host = f"[{host}]"
            netloc = f"***:***@{host}" if parts.password is not None else f"***@{host}"
            if parts.port is not None:
                netloc = f"{netloc}:{parts.port}"
            return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    except Exception:
        pass
    return _URL_CREDS_RE.sub(r"\1***:***@", url)


def mask_text(text: str) -> str:
    """Redact any URL credentials embedded inside arbitrary error messages."""
    if not isinstance(text, str) or not text:
        return ""
    return _URL_CREDS_RE.sub(r"\1***:***@", text)
