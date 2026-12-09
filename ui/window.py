"""Main GTK 4 application window for MiniBrowser."""

from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("WebKit", "6.0")
from gi.repository import Gdk, Gtk, WebKit

from browser.engine import BrowserEngine
from config.settings import APP_TITLE, DEFAULT_HEIGHT, DEFAULT_WIDTH
from inspector.panel import InspectorPanel
from ui.toolbar import BrowserToolbar


class BrowserWindow(Gtk.ApplicationWindow):
    """Minimal browser window with WebKitWebView and lazy-loaded Inspector."""

    def __init__(self, app: Gtk.Application, engine: BrowserEngine) -> None:
        super().__init__(
            application=app,
            title=APP_TITLE,
            default_width=DEFAULT_WIDTH,
            default_height=DEFAULT_HEIGHT,
        )
        self.engine = engine
        self._inspector: Optional[InspectorPanel] = None
        self._inspector_open = False

        self._load_css()

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(root)

        self.toolbar = BrowserToolbar(
            on_back=self.engine.go_back,
            on_forward=self.engine.go_forward,
            on_reload=self.engine.reload,
            on_navigate=self._on_navigate,
            on_toggle_inspector=self.set_inspector_open,
        )
        root.append(self.toolbar)
        self.engine.on_create_popup = self._on_create_popup
        self.engine.on_cookies_changed = self._on_cookies_changed

        self._paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        self._paned.set_vexpand(True)
        self._paned.set_hexpand(True)
        self._paned.set_resize_start_child(True)
        self._paned.set_resize_end_child(False)
        self._paned.set_shrink_start_child(False)
        self._paned.set_shrink_end_child(False)

        self.engine.webview.set_vexpand(True)
        self.engine.webview.set_hexpand(True)
        self._paned.set_start_child(self.engine.webview)
        root.append(self._paned)

        # WebView signals
        self.engine.webview.connect("notify::uri", self._on_uri_changed)
        self.engine.webview.connect("notify::title", self._on_title_changed)
        self.engine.webview.connect("load-changed", self._on_load_changed)

        # Global Ctrl + H shortcut
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self.engine.load_start_page()

    @staticmethod
    def _load_css() -> None:
        css_path = Path(__file__).parent / "styles.css"
        if css_path.exists():
            provider = Gtk.CssProvider()
            provider.load_from_path(str(css_path))
            display = Gdk.Display.get_default()
            if display is not None:
                Gtk.StyleContext.add_provider_for_display(
                    display,
                    provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )

    def _on_create_popup(self, popup_webview: WebKit.WebView) -> None:
        """Open a child window for OAuth/Login popups sharing the same session."""
        popup_win = Gtk.Window(
            title=f"Sign In — {APP_TITLE}",
            transient_for=self,
            default_width=520,
            default_height=680,
        )
        popup_webview.set_vexpand(True)
        popup_webview.set_hexpand(True)
        popup_win.set_child(popup_webview)

        popup_webview.connect("ready-to-show", lambda *_: popup_win.present())
        popup_webview.connect("close", lambda *_: popup_win.close())
        popup_webview.connect(
            "notify::title",
            lambda wv, _p: popup_win.set_title(
                f"{wv.get_title()} — {APP_TITLE}" if wv.get_title() else APP_TITLE
            ),
        )
        popup_win.connect("close-request", self._on_popup_closed)

    def _on_popup_closed(self, _win: Gtk.Window) -> bool:
        if self._inspector_open and self._inspector:
            self._inspector.refresh_active()
        return False

    def _on_cookies_changed(self) -> None:
        if self._inspector_open and self._inspector:
            self._inspector.cookies_tab.refresh()

    def _on_navigate(self, raw_text: str) -> None:
        self.engine.navigate(raw_text)
        self.engine.webview.grab_focus()

    def _on_uri_changed(self, webview: WebKit.WebView, _pspec) -> None:
        uri = webview.get_uri() or ""
        self.toolbar.set_url(uri)
        self.toolbar.update_nav_state(
            webview.can_go_back(),
            webview.can_go_forward(),
        )

    def _on_title_changed(self, webview: WebKit.WebView, _pspec) -> None:
        title = webview.get_title()
        self.set_title(f"{title} — {APP_TITLE}" if title else APP_TITLE)

    def _on_load_changed(self, webview: WebKit.WebView, load_event: WebKit.LoadEvent) -> None:
        self.toolbar.update_nav_state(
            webview.can_go_back(),
            webview.can_go_forward(),
        )
        if load_event == WebKit.LoadEvent.FINISHED and self._inspector_open and self._inspector:
            self._inspector.refresh_active()

    def _on_key_pressed(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        state: Gdk.ModifierType,
    ) -> bool:
        ctrl_pressed = bool(state & Gdk.ModifierType.CONTROL_MASK)
        if ctrl_pressed and keyval in (Gdk.KEY_h, Gdk.KEY_H):
            self.set_inspector_open(not self._inspector_open)
            return True
        return False

    def set_inspector_open(self, open_panel: bool) -> None:
        self._inspector_open = open_panel
        self.toolbar.set_inspector_active(open_panel)

        if open_panel:
            if self._inspector is None:
                self._inspector = InspectorPanel(self.engine, self)
            if self._paned.get_end_child() is None:
                self._paned.set_end_child(self._inspector)
            self._inspector.set_visible(True)
            self._inspector.refresh_active()
        else:
            if self._inspector is not None:
                self._inspector.set_visible(False)
                self._paned.set_end_child(None)
