"""Lazy-loaded Inspector panel container (Ctrl + H)."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from browser.engine import BrowserEngine
from inspector.console import ConsoleInspector
from inspector.cookies import CookieInspector


class InspectorPanel(Gtk.Box):
    """Developer inspector panel housing Cookie management and JS Console."""

    def __init__(self, engine: BrowserEngine, parent_window: Gtk.Window) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("inspector-panel")
        self.set_size_request(-1, 260)

        self._notebook = Gtk.Notebook()
        self._notebook.set_vexpand(True)
        self._notebook.set_hexpand(True)

        self.cookies_tab = CookieInspector(engine, parent_window)
        self.console_tab = ConsoleInspector(engine)
        self._notebook.append_page(self.cookies_tab, Gtk.Label(label="Cookies"))
        self._notebook.append_page(self.console_tab, Gtk.Label(label="Console"))

        self.append(self._notebook)

    def refresh_active(self) -> None:
        """Refresh the currently visible inspector tab."""
        self.cookies_tab.refresh()
