"""External Google OAuth handoff and minibrowser:// callback URI parsing."""

from typing import Optional
from urllib.parse import parse_qs, unquote, urlparse

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio

_GOOGLE_AUTH_PATHS = (
    "/o/oauth2",
    "/v3/signin",
    "/signin",
    "/ServiceLogin",
    "/AccountChooser",
    "/InteractiveLogin",
    "/AddSession",
)


def is_google_auth_url(uri: str) -> bool:
    """Return True if `uri` is a Google Sign-In / OAuth authorization endpoint."""
    if not uri:
        return False
    parsed = urlparse(uri)
    host = (parsed.hostname or "").lower()
    if host != "accounts.google.com":
        return False
    return any(parsed.path.startswith(prefix) for prefix in _GOOGLE_AUTH_PATHS)


def open_in_system_browser(uri: str) -> bool:
    """Open `uri` in the user's default system browser (e.g. Chrome)."""
    try:
        return bool(Gio.AppInfo.launch_default_for_uri(uri, None))
    except Exception:
        return False


def parse_callback_uri(raw_uri: str) -> Optional[str]:
    """Extract a target http(s) URL from a minibrowser:// callback URI."""
    if not raw_uri or not raw_uri.startswith("minibrowser://"):
        return None

    parsed = urlparse(raw_uri)
    qs = parse_qs(parsed.query)
    if "url" in qs and qs["url"]:
        target = unquote(qs["url"][0]).strip()
        if target.startswith(("http://", "https://")):
            return target

    remainder = raw_uri[len("minibrowser://"):].strip()
    if remainder.startswith(("http://", "https://")):
        return remainder

    return None


def register_uri_scheme_handler() -> None:
    """Register minibrowser:// desktop URI handler for OAuth return redirects."""
    try:
        apps_dir = Path.home() / ".local" / "share" / "applications"
        apps_dir.mkdir(parents=True, exist_ok=True)
        main_py = Path(__file__).resolve().parent.parent / "main.py"
        desktop_file = apps_dir / "minibrowser.desktop"
        desktop_file.write_text(
            "[Desktop Entry]\n"
            "Name=MiniBrowser\n"
            f"Exec={sys.executable} {main_py} %u\n"
            "Type=Application\n"
            "Terminal=false\n"
            "NoDisplay=true\n"
            "MimeType=x-scheme-handler/minibrowser;\n",
            encoding="utf-8",
        )
        subprocess.run(
            ["xdg-mime", "default", "minibrowser.desktop", "x-scheme-handler/minibrowser"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
