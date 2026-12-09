"""Entry point for MiniBrowser."""

import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, Gtk

from api.server import ApiServerManager
from browser.engine import BrowserEngine
from browser.lifecycle import AppLifecycle
from browser.oauth_handoff import parse_callback_uri, register_uri_scheme_handler
from config.settings import API_HOST, API_TOKEN_PATH, BROWSER_API_PORT, COOKIE_API_PORT, APP_ID
from ui.window import BrowserWindow


class MiniBrowserApp(Gtk.Application):
    """GTK 4 Application managing MiniBrowser lifecycle and minibrowser:// callbacks."""

    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )
        self.lifecycle = AppLifecycle()
        self.engine: BrowserEngine | None = None
        self.window: BrowserWindow | None = None
        self.api_manager: ApiServerManager | None = None

    def _ensure_window(self) -> BrowserWindow:
        if self.window is None:
            register_uri_scheme_handler()
            self.engine = BrowserEngine()
            self.api_manager = ApiServerManager(self.engine, self.lifecycle)
            _token, cookie_port, browser_port = self.api_manager.start()
            print(
                f"MiniBrowser APIs listening on "
                f"http://{API_HOST}:{cookie_port} (Cookie API) and "
                f"http://{API_HOST}:{browser_port} (Browser API). "
                f"Token file: {API_TOKEN_PATH}"
            )
            self.window = BrowserWindow(self, self.engine)
        return self.window

    def do_activate(self) -> None:
        window = self._ensure_window()
        window.present()

    def do_open(self, files, _n_files: int, _hint: str) -> None:
        window = self._ensure_window()
        for gfile in files:
            raw_uri = gfile.get_uri() or ""
            target = parse_callback_uri(raw_uri)
            if target and self.engine is not None:
                self.engine.load_uri(target)
                break
        window.present()

    def do_shutdown(self) -> None:
        self.lifecycle.shutdown()
        Gtk.Application.do_shutdown(self)


def main() -> int:
    app = MiniBrowserApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
