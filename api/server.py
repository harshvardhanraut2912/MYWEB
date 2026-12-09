"""Uvicorn server lifecycle manager for MiniBrowser local APIs."""

import json
import os
import socket
import threading

import uvicorn

from api.browser_api import create_browser_api
from api.cookie_api import create_cookie_api
from api.security import ensure_allowed_domains_file, get_or_create_api_token
from browser.engine import BrowserEngine
from browser.lifecycle import AppLifecycle
from config.settings import API_HOST, BROWSER_API_PORT, CONFIG_DIR, COOKIE_API_PORT


def _pick_available_port(preferred: int, exclude: set[int]) -> int:
    """Return `preferred` if free on 127.0.0.1, otherwise find the next free port."""
    for candidate in range(preferred, preferred + 50):
        if candidate in exclude:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex((API_HOST, candidate)) != 0:
                return candidate
    return preferred


class ApiServerManager:
    """Runs Cookie API and Browser API on 127.0.0.1 in background threads."""

    def __init__(self, engine: BrowserEngine, lifecycle: AppLifecycle) -> None:
        self._servers: list[uvicorn.Server] = []
        self._threads: list[threading.Thread] = []
        self._engine = engine
        self._lifecycle = lifecycle
        self.cookie_port: int = COOKIE_API_PORT
        self.browser_port: int = BROWSER_API_PORT

    def start(self) -> tuple[str, int, int]:
        """Initialize security config, start both FastAPI servers, and return (token, cookie_port, browser_port)."""
        token = get_or_create_api_token()
        ensure_allowed_domains_file()

        pref_cookie = int(os.environ.get("MINIBROWSER_COOKIE_PORT", COOKIE_API_PORT))
        pref_browser = int(os.environ.get("MINIBROWSER_BROWSER_PORT", BROWSER_API_PORT))

        self.cookie_port = _pick_available_port(pref_cookie, set())
        self.browser_port = _pick_available_port(pref_browser, {self.cookie_port})

        ports_file = CONFIG_DIR / "api_ports.json"
        ports_file.write_text(
            json.dumps(
                {
                    "host": API_HOST,
                    "cookie_api_port": self.cookie_port,
                    "browser_api_port": self.browser_port,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        cookie_app = create_cookie_api(self._engine)
        browser_app = create_browser_api(self._engine)

        self._launch_server(cookie_app, self.cookie_port, "cookie-api")
        self._launch_server(browser_app, self.browser_port, "browser-api")
        self._lifecycle.register_shutdown_hook(self.stop)
        return token, self.cookie_port, self.browser_port

    def _launch_server(self, app, port: int, name: str) -> None:
        config = uvicorn.Config(
            app=app,
            host=API_HOST,
            port=port,
            log_level="warning",
            access_log=False,
        )
        server = uvicorn.Server(config)
        server.install_signal_handlers = lambda: None

        thread = threading.Thread(target=server.run, name=name, daemon=True)
        thread.start()
        self._servers.append(server)
        self._threads.append(thread)

    def stop(self) -> None:
        for server in self._servers:
            server.should_exit = True
        for thread in self._threads:
            thread.join(timeout=2.0)
