"""Core WebKitGTK browser engine and native CookieManager wrapper."""

import base64
import json
from typing import Any, Callable, Optional
from urllib.parse import urlparse

import gi

gi.require_version("WebKit", "6.0")
gi.require_version("Soup", "3.0")
from gi.repository import GLib, Soup, WebKit

from browser.navigation import normalize_input
from browser.profile import create_persistent_session
from config.settings import START_PAGE_HTML

_SAME_SITE_MAP = {
    "lax": Soup.SameSitePolicy.LAX,
    "strict": Soup.SameSitePolicy.STRICT,
    "none": Soup.SameSitePolicy.NONE,
}


def encode_cookie_id(name: str, domain: str, path: str) -> str:
    """Create a URL-safe deterministic ID for a cookie's (name, domain, path) tuple."""
    raw = f"{name}\0{domain}\0{path}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def cookie_to_dict(cookie: Soup.Cookie) -> dict:
    """Convert a Soup.Cookie into a plain dictionary without logging its value."""
    expires_dt = cookie.get_expires()
    is_session = expires_dt is None
    expires_str = expires_dt.format("%Y-%m-%d %H:%M:%S UTC") if expires_dt else "Session"
    expires_ts = expires_dt.to_unix() if expires_dt else None
    same_site = cookie.get_same_site_policy().value_nick.capitalize()
    name = cookie.get_name() or ""
    domain = cookie.get_domain() or ""
    path = cookie.get_path() or "/"

    return {
        "id": encode_cookie_id(name, domain, path),
        "cookie": cookie,
        "name": name,
        "value": cookie.get_value() or "",
        "domain": domain,
        "path": path,
        "expires": expires_str,
        "expires_ts": expires_ts,
        "http_only": bool(cookie.get_http_only()),
        "secure": bool(cookie.get_secure()),
        "same_site": same_site,
        "is_session": is_session,
    }


def dict_to_soup_cookie(data: dict) -> Soup.Cookie:
    """Build a Soup.Cookie from dictionary attributes."""
    name = str(data.get("name", "")).strip()
    value = str(data.get("value", ""))
    domain = str(data.get("domain", "")).strip()
    path = str(data.get("path", "/") or "/").strip()
    is_session = bool(data.get("is_session", True))
    max_age = -1 if is_session else int(data.get("max_age", 86400))

    cookie = Soup.Cookie.new(name, value, domain, path, max_age)

    if not is_session and data.get("expires_ts"):
        dt = GLib.DateTime.new_from_unix_utc(int(data["expires_ts"]))
        if dt is not None:
            cookie.set_expires(dt)

    cookie.set_http_only(bool(data.get("http_only", False)))
    cookie.set_secure(bool(data.get("secure", False)))

    same_site_key = str(data.get("same_site", "Lax")).strip().lower()
    cookie.set_same_site_policy(_SAME_SITE_MAP.get(same_site_key, Soup.SameSitePolicy.LAX))
    return cookie


class BrowserEngine:
    """Manages WebKit.WebView, persistent NetworkSession, and WebKit.CookieManager."""

    def __init__(self) -> None:
        self.network_session, self.cookie_manager = create_persistent_session()

        web_context = WebKit.WebContext.get_default()
        web_context.set_cache_model(WebKit.CacheModel.WEB_BROWSER)
        web_context.set_preferred_languages(["en-US", "en"])

        self.webview = WebKit.WebView(network_session=self.network_session)
        self.on_create_popup: Optional[Callable[[WebKit.WebView], None]] = None
        self.on_cookies_changed: Optional[Callable[[], None]] = None

        settings = self.webview.get_settings()
        settings.set_user_agent(
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/18.0 Safari/605.1.15"
        )
        settings.set_enable_javascript(True)
        settings.set_enable_javascript_markup(True)
        settings.set_enable_html5_local_storage(True)
        settings.set_enable_html5_database(True)
        settings.set_enable_webgl(True)
        settings.set_enable_webaudio(True)
        settings.set_enable_media(True)
        settings.set_enable_media_capabilities(True)
        settings.set_enable_mediasource(True)
        settings.set_enable_2d_canvas_acceleration(True)
        settings.set_enable_site_specific_quirks(True)
        settings.set_enable_page_cache(True)
        settings.set_enable_smooth_scrolling(True)
        settings.set_enable_back_forward_navigation_gestures(True)
        settings.set_enable_developer_extras(True)

        self.webview.connect("create", self._on_create_webview)

    def _on_create_webview(
        self,
        webview: WebKit.WebView,
        _navigation_action: WebKit.NavigationAction,
    ) -> Optional[WebKit.WebView]:
        """Create a related WebView for OAuth popups so cookies and window.opener work."""
        popup_webview = WebKit.WebView(
            related_view=webview,
            settings=webview.get_settings(),
        )
        if self.on_create_popup is not None:
            self.on_create_popup(popup_webview)
            return popup_webview
        return None

    def load_start_page(self) -> None:
        """Load the lightweight built-in start page."""
        self.webview.load_html(START_PAGE_HTML, "about:minibrowser")

    def navigate(self, raw_input: str) -> str:
        """Normalize user input and load the resulting URI."""
        target = normalize_input(raw_input)
        self.webview.load_uri(target)
        return target

    def load_uri(self, uri: str) -> None:
        self.webview.load_uri(uri)

    def go_back(self) -> None:
        if self.webview.can_go_back():
            self.webview.go_back()

    def go_forward(self) -> None:
        if self.webview.can_go_forward():
            self.webview.go_forward()

    def reload(self) -> None:
        self.webview.reload()

    def get_uri(self) -> str:
        return self.webview.get_uri() or ""

    def get_title(self) -> str:
        return self.webview.get_title() or ""

    def get_status(self) -> dict:
        return {
            "url": self.get_uri(),
            "title": self.get_title(),
            "can_go_back": bool(self.webview.can_go_back()),
            "can_go_forward": bool(self.webview.can_go_forward()),
        }

    def evaluate_javascript(
        self,
        code: str,
        callback: Callable[[Any, Optional[str]], None],
    ) -> None:
        """Evaluate synchronous JavaScript in the current page."""

        def _on_done(webview: WebKit.WebView, result) -> None:
            try:
                js_val = webview.evaluate_javascript_finish(result)
                callback(self._jsc_to_python(js_val), None)
            except GLib.Error as err:
                callback(None, err.message)

        self.webview.evaluate_javascript(code, -1, None, None, None, _on_done)

    def call_async_javascript(
        self,
        body: str,
        arguments: Optional[dict[str, Any]],
        callback: Callable[[Any, Optional[str]], None],
    ) -> None:
        """Evaluate an async JavaScript function body (supports await)."""
        variant = GLib.Variant("a{sv}", {
            k: GLib.Variant("s", json.dumps(v) if not isinstance(v, str) else v)
            for k, v in (arguments or {}).items()
        }) if arguments else None

        def _on_done(webview: WebKit.WebView, result) -> None:
            try:
                js_val = webview.call_async_javascript_function_finish(result)
                callback(self._jsc_to_python(js_val), None)
            except GLib.Error as err:
                callback(None, err.message)

        self.webview.call_async_javascript_function(
            body, -1, variant, None, None, None, _on_done
        )

    @staticmethod
    def _jsc_to_python(js_val) -> Any:
        if js_val is None or js_val.is_undefined() or js_val.is_null():
            return None
        json_str = js_val.to_json(0)
        if json_str is not None:
            try:
                return json.loads(json_str)
            except ValueError:
                return json_str
        return js_val.to_string()

    def get_current_host(self) -> str:
        uri = self.get_uri()
        if not uri or uri.startswith(("about:", "data:")):
            return ""
        return urlparse(uri).hostname or ""

    def get_cookies_for_uri(
        self,
        uri: str,
        callback: Callable[[list[dict], Optional[str]], None],
    ) -> None:
        """Fetch all cookies applicable to `uri` via WebKit.CookieManager."""
        if not uri or uri.startswith(("about:", "data:")):
            callback([], None)
            return

        def _on_done(manager: WebKit.CookieManager, result) -> None:
            try:
                cookies = manager.get_cookies_finish(result)
                callback([cookie_to_dict(c) for c in cookies], None)
            except GLib.Error as err:
                callback([], err.message)

        self.cookie_manager.get_cookies(uri, None, _on_done)

    def get_all_cookies(
        self,
        callback: Callable[[list[dict], Optional[str]], None],
    ) -> None:
        """Fetch all cookies stored in WebKit.CookieManager."""

        def _on_done(manager: WebKit.CookieManager, result) -> None:
            try:
                cookies = manager.get_all_cookies_finish(result)
                callback([cookie_to_dict(c) for c in cookies], None)
            except GLib.Error as err:
                callback([], err.message)

        self.cookie_manager.get_all_cookies(None, _on_done)

    def _notify_cookies_changed(self) -> None:
        if self.on_cookies_changed is not None:
            self.on_cookies_changed()

    def add_cookie(
        self,
        cookie_data: dict,
        callback: Callable[[bool, Optional[str]], None],
    ) -> None:
        """Add a cookie to WebKit.CookieManager."""
        try:
            cookie = dict_to_soup_cookie(cookie_data)
        except Exception as exc:
            callback(False, str(exc))
            return

        def _on_done(manager: WebKit.CookieManager, result) -> None:
            try:
                ok = manager.add_cookie_finish(result)
                if ok:
                    self._notify_cookies_changed()
                callback(bool(ok), None)
            except GLib.Error as err:
                callback(False, err.message)

        self.cookie_manager.add_cookie(cookie, None, _on_done)

    def delete_cookie(
        self,
        cookie: Soup.Cookie,
        callback: Callable[[bool, Optional[str]], None],
    ) -> None:
        """Delete a single Soup.Cookie from WebKit.CookieManager."""

        def _on_done(manager: WebKit.CookieManager, result) -> None:
            try:
                ok = manager.delete_cookie_finish(result)
                if ok:
                    self._notify_cookies_changed()
                callback(bool(ok), None)
            except GLib.Error as err:
                callback(False, err.message)

        self.cookie_manager.delete_cookie(cookie, None, _on_done)

    def update_cookie(
        self,
        old_cookie: Optional[Soup.Cookie],
        new_data: dict,
        callback: Callable[[bool, Optional[str]], None],
    ) -> None:
        """Replace an existing cookie in WebKit.CookieManager."""
        if old_cookie is None:
            self.add_cookie(new_data, callback)
            return

        def _after_delete(ok: bool, err: Optional[str]) -> None:
            if err:
                callback(False, err)
                return
            self.add_cookie(new_data, callback)

        self.delete_cookie(old_cookie, _after_delete)

    def delete_all_cookies_for_uri(
        self,
        uri: str,
        callback: Callable[[bool, Optional[str]], None],
    ) -> None:
        """Delete all cookies associated with `uri`."""

        def _on_cookies(items: list[dict], err: Optional[str]) -> None:
            if err:
                callback(False, err)
                return
            if not items:
                callback(True, None)
                return

            remaining = len(items)
            errors: list[str] = []

            def _one_deleted(_ok: bool, del_err: Optional[str]) -> None:
                nonlocal remaining
                if del_err:
                    errors.append(del_err)
                remaining -= 1
                if remaining == 0:
                    callback(len(errors) == 0, "; ".join(errors) if errors else None)

            for item in items:
                self.delete_cookie(item["cookie"], _one_deleted)

        self.get_cookies_for_uri(uri, _on_cookies)
