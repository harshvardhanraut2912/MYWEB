"""Compact browser navigation toolbar."""

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


class BrowserToolbar(Gtk.Box):
    """Top toolbar with Back, Forward, Reload, URL/Search entry, and Inspector toggle."""

    def __init__(
        self,
        on_back: Callable[[], None],
        on_forward: Callable[[], None],
        on_reload: Callable[[], None],
        on_navigate: Callable[[str], None],
        on_toggle_inspector: Callable[[bool], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.add_css_class("browser-toolbar")
        self._on_toggle_inspector = on_toggle_inspector
        self._syncing_toggle = False

        self.back_btn = Gtk.Button.new_from_icon_name("go-previous-symbolic")
        self.back_btn.set_tooltip_text("Back")
        self.back_btn.set_sensitive(False)
        self.back_btn.connect("clicked", lambda *_: on_back())

        self.forward_btn = Gtk.Button.new_from_icon_name("go-next-symbolic")
        self.forward_btn.set_tooltip_text("Forward")
        self.forward_btn.set_sensitive(False)
        self.forward_btn.connect("clicked", lambda *_: on_forward())

        self.reload_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        self.reload_btn.set_tooltip_text("Reload")
        self.reload_btn.connect("clicked", lambda *_: on_reload())

        self.url_entry = Gtk.Entry()
        self.url_entry.set_hexpand(True)
        self.url_entry.set_placeholder_text("Enter URL or search Google...")
        self.url_entry.connect("activate", lambda entry: on_navigate(entry.get_text()))

        self.inspector_btn = Gtk.ToggleButton(label="Inspector")
        self.inspector_btn.set_tooltip_text("Toggle Inspector (Ctrl+H)")
        self.inspector_btn.connect("toggled", self._handle_inspector_toggled)

        self.append(self.back_btn)
        self.append(self.forward_btn)
        self.append(self.reload_btn)
        self.append(self.url_entry)
        self.append(self.inspector_btn)

    def _handle_inspector_toggled(self, btn: Gtk.ToggleButton) -> None:
        if not self._syncing_toggle:
            self._on_toggle_inspector(btn.get_active())

    def set_inspector_active(self, active: bool) -> None:
        self._syncing_toggle = True
        self.inspector_btn.set_active(active)
        self._syncing_toggle = False

    def set_url(self, uri: str) -> None:
        if uri == "about:minibrowser":
            self.url_entry.set_text("")
        else:
            self.url_entry.set_text(uri)

    def update_nav_state(self, can_back: bool, can_forward: bool) -> None:
        self.back_btn.set_sensitive(can_back)
        self.forward_btn.set_sensitive(can_forward)
