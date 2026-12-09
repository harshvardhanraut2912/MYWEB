"""URL normalization and search query handling."""

import re
from urllib.parse import quote_plus

from config.settings import SEARCH_URL_TEMPLATE

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
_LOCALHOST_RE = re.compile(r"^localhost(:\d+)?(/.*)?$", re.IGNORECASE)
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d+)?(/.*)?$")
_DOMAIN_RE = re.compile(r"^[^\s/]+\.[a-zA-Z]{2,}(:\d+)?(/.*)?$")


def normalize_input(raw_text: str) -> str:
    """Convert user input into a navigable URI or a Google search URL."""
    text = raw_text.strip()
    if not text:
        return "about:blank"

    if _SCHEME_RE.match(text) or text.startswith(("about:", "data:", "file:")):
        return text

    if " " not in text and (
        _LOCALHOST_RE.match(text)
        or _IPV4_RE.match(text)
        or _DOMAIN_RE.match(text)
    ):
        return f"https://{text}"

    return SEARCH_URL_TEMPLATE.format(query=quote_plus(text))
