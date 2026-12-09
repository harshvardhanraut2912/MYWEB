"""Persistent browser profile and WebKitNetworkSession initialization."""

import gi

gi.require_version("WebKit", "6.0")
from gi.repository import WebKit

from config.settings import (
    CACHE_DIR,
    CONFIG_DIR,
    COOKIES_DB_PATH,
    PROFILE_DIR,
    STORAGE_DIR,
)


def ensure_profile_directories() -> None:
    """Create the isolated MiniBrowser data directories if they do not exist."""
    for directory in (PROFILE_DIR, CACHE_DIR, STORAGE_DIR, CONFIG_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def create_persistent_session() -> tuple[WebKit.NetworkSession, WebKit.CookieManager]:
    """Create a persistent WebKit.NetworkSession with SQLite cookie storage."""
    ensure_profile_directories()
    session = WebKit.NetworkSession.new(str(PROFILE_DIR), str(CACHE_DIR))
    cookie_manager = session.get_cookie_manager()
    cookie_manager.set_persistent_storage(
        str(COOKIES_DB_PATH),
        WebKit.CookiePersistentStorage.SQLITE,
    )
    cookie_manager.set_accept_policy(WebKit.CookieAcceptPolicy.ALWAYS)
    return session, cookie_manager
