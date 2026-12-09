"""Security helpers for local MiniBrowser APIs (bearer token and domain allowlist)."""

import json
import os
import secrets
from typing import Optional
from urllib.parse import urlparse

from fastapi import Header, HTTPException, status

from config.settings import (
    ALLOWED_DOMAINS_PATH,
    API_TOKEN_PATH,
    CONFIG_DIR,
    DEFAULT_ALLOWED_DOMAINS,
)

_CACHED_TOKEN: Optional[str] = None


def get_or_create_api_token() -> str:
    """Load or generate the local random API token with 0600 permissions."""
    global _CACHED_TOKEN
    if _CACHED_TOKEN:
        return _CACHED_TOKEN

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if API_TOKEN_PATH.exists():
        token = API_TOKEN_PATH.read_text(encoding="utf-8").strip()
        if token:
            _CACHED_TOKEN = token
            return token

    token = secrets.token_urlsafe(32)
    API_TOKEN_PATH.write_text(token + "\n", encoding="utf-8")
    os.chmod(API_TOKEN_PATH, 0o600)
    _CACHED_TOKEN = token
    return token


def ensure_allowed_domains_file() -> None:
    """Create the default allowed_domains.json config if it does not exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not ALLOWED_DOMAINS_PATH.exists():
        ALLOWED_DOMAINS_PATH.write_text(
            json.dumps(["localhost", "127.0.0.1"], indent=2) + "\n",
            encoding="utf-8",
        )


def get_allowed_domains() -> set[str]:
    """Return the set of approved test domains."""
    domains = {d.lower() for d in DEFAULT_ALLOWED_DOMAINS}
    ensure_allowed_domains_file()
    try:
        loaded = json.loads(ALLOWED_DOMAINS_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            for item in loaded:
                if isinstance(item, str) and item.strip():
                    domains.add(item.strip().lower().lstrip("."))
    except Exception:
        pass

    env_domains = os.environ.get("MINIBROWSER_ALLOWED_DOMAINS", "")
    for item in env_domains.split(","):
        if item.strip():
            domains.add(item.strip().lower().lstrip("."))
    return domains


def extract_host(domain_or_url: str) -> str:
    """Extract a normalized lowercase hostname from a domain or URL."""
    raw = (domain_or_url or "").strip()
    if not raw:
        return ""
    if "://" in raw:
        return (urlparse(raw).hostname or "").lower()
    return raw.split("/")[0].split(":")[0].lstrip(".").lower()


def is_domain_allowed(domain_or_url: str) -> bool:
    """Check whether a domain or URL host is in the approved test domain list."""
    host = extract_host(domain_or_url)
    if not host:
        return False
    allowed = get_allowed_domains()
    return any(host == d or host.endswith(f".{d}") for d in allowed)


def require_allowed_domain(domain_or_url: str) -> str:
    """Validate domain ownership/allowlist or raise HTTP 403."""
    host = extract_host(domain_or_url)
    if not host or not is_domain_allowed(host):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Domain is not in the approved test domains allowlist.",
        )
    return host


def require_api_token(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
) -> str:
    """FastAPI dependency enforcing local bearer or X-API-Key token authentication."""
    expected = get_or_create_api_token()
    provided = ""
    if authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()
    elif x_api_key:
        provided = x_api_key.strip()

    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: missing or invalid local API token.",
        )
    return provided
