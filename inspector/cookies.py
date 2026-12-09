"""Native WebKitCookieManager inspector tab for viewing and editing cookies."""

from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GObject, Gtk

from browser.engine import BrowserEngine


class CookieItem(GObject.Object):
    """GObject wrapper representing a single cookie row in Gtk.ColumnView."""

    name = GObject.Property(type=str, default="")
    value = GObject.Property(type=str, default="")
    domain = GObject.Property(type=str, default="")
    path = GObject.Property(type=str, default="/")
    expires = GObject.Property(type=str, default="Session")
    http_only = GObject.Property(type=str, default="No")
    secure = GObject.Property(type=str, default="No")
    same_site = GObject.Property(type=str, default="Lax")
    session = GObject.Property(type=str, default="Yes")

    def __init__(self, data: dict) -> None:
        super().__init__()
        self.raw_data = data
        self.name = data["name"]
        self.value = data["value"]
        self.domain = data["domain"]
        self.path = data["path"]
        self.expires = data["expires"]
        self.http_only = "Yes" if data["http_only"] else "No"
        self.secure = "Yes" if data["secure"] else "No"
        self.same_site = data["same_site"]
        self.session = "Yes" if data["is_session"] else "No"


class CookieEditorDialog(Gtk.Window):
    """Modal dialog for adding or editing a cookie in WebKitCookieManager."""

    def __init__(
        self,
        parent: Gtk.Window,
        default_domain: str,
        on_save,
        existing: Optional[dict] = None,
    ) -> None:
        super().__init__(
            title="Edit Cookie" if existing else "Add Cookie",
            transient_for=parent,
            modal=True,
            default_width=420,
        )
        self._on_save = on_save
        self._existing = existing

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        box.set_margin_start(14)
        box.set_margin_end(14)
        self.set_child(box)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        box.append(grid)

        self.name_entry = Gtk.Entry(hexpand=True)
        self.value_entry = Gtk.Entry(hexpand=True)
        self.domain_entry = Gtk.Entry(hexpand=True)
        self.path_entry = Gtk.Entry(hexpand=True)
        self.session_check = Gtk.CheckButton(label="Session cookie (expires on close)")
        self.max_age_spin = Gtk.SpinButton.new_with_range(1, 315360000, 60)
        self.max_age_spin.set_value(86400)
        self.http_only_check = Gtk.CheckButton(label="HttpOnly")
        self.secure_check = Gtk.CheckButton(label="Secure")
        self.same_site_dropdown = Gtk.DropDown.new_from_strings(["Lax", "Strict", "None"])

        if existing:
            self.name_entry.set_text(existing["name"])
            self.value_entry.set_text(existing["value"])
            self.domain_entry.set_text(existing["domain"])
            self.path_entry.set_text(existing["path"])
            self.session_check.set_active(existing["is_session"])
            self.http_only_check.set_active(existing["http_only"])
            self.secure_check.set_active(existing["secure"])
            idx_map = {"Lax": 0, "Strict": 1, "None": 2}
            self.same_site_dropdown.set_selected(idx_map.get(existing["same_site"], 0))
        else:
            self.domain_entry.set_text(default_domain)
            self.path_entry.set_text("/")
            self.session_check.set_active(True)
            self.same_site_dropdown.set_selected(0)

        self.max_age_spin.set_sensitive(not self.session_check.get_active())
        self.session_check.connect("toggled", self._on_session_toggled)

        rows = [
            ("Name", self.name_entry),
            ("Value", self.value_entry),
            ("Domain", self.domain_entry),
            ("Path", self.path_entry),
            ("Expires (sec)", self.max_age_spin),
            ("SameSite", self.same_site_dropdown),
        ]
        for row_idx, (label_text, widget) in enumerate(rows):
            lbl = Gtk.Label(label=label_text, xalign=0)
            grid.attach(lbl, 0, row_idx, 1, 1)
            grid.attach(widget, 1, row_idx, 1, 1)

        flags_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        flags_box.append(self.session_check)
        flags_box.append(self.http_only_check)
        flags_box.append(self.secure_check)
        box.append(flags_box)

        self.error_label = Gtk.Label(xalign=0)
        self.error_label.add_css_class("error-text")
        box.append(self.error_label)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, halign=Gtk.Align.END)
        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.connect("clicked", lambda *_: self.close())
        save_btn = Gtk.Button(label="Save")
        save_btn.add_css_class("suggested-action")
        save_btn.connect("clicked", self._handle_save)
        btn_box.append(cancel_btn)
        btn_box.append(save_btn)
        box.append(btn_box)

    def _on_session_toggled(self, check: Gtk.CheckButton) -> None:
        self.max_age_spin.set_sensitive(not check.get_active())

    def _handle_save(self, *_) -> None:
        name = self.name_entry.get_text().strip()
        domain = self.domain_entry.get_text().strip()
        if not name:
            self.error_label.set_text("Cookie name is required.")
            return
        if not domain:
            self.error_label.set_text("Cookie domain is required.")
            return

        same_site_options = ["Lax", "Strict", "None"]
        same_site = same_site_options[self.same_site_dropdown.get_selected()]

        payload = {
            "name": name,
            "value": self.value_entry.get_text(),
            "domain": domain,
            "path": self.path_entry.get_text().strip() or "/",
            "is_session": self.session_check.get_active(),
            "max_age": int(self.max_age_spin.get_value()),
            "http_only": self.http_only_check.get_active(),
            "secure": self.secure_check.get_active(),
            "same_site": same_site,
        }
        self._on_save(payload, self._existing)
        self.close()


class CookieInspector(Gtk.Box):
    """Inspector tab displaying and managing cookies via WebKitCookieManager."""

    def __init__(self, engine: BrowserEngine, parent_window: Gtk.Window) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._engine = engine
        self._parent_window = parent_window

        self.set_margin_top(6)
        self.set_margin_bottom(6)
        self.set_margin_start(6)
        self.set_margin_end(6)

        # Action bar
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.refresh_btn = Gtk.Button(label="Refresh")
        self.add_btn = Gtk.Button(label="Add")
        self.edit_btn = Gtk.Button(label="Edit")
        self.delete_btn = Gtk.Button(label="Delete")
        self.delete_all_btn = Gtk.Button(label="Delete All")
        self.status_label = Gtk.Label(xalign=1, hexpand=True)
        self.status_label.add_css_class("dim-label")

        self.refresh_btn.connect("clicked", lambda *_: self.refresh())
        self.add_btn.connect("clicked", self._on_add_clicked)
        self.edit_btn.connect("clicked", self._on_edit_clicked)
        self.delete_btn.connect("clicked", self._on_delete_clicked)
        self.delete_all_btn.connect("clicked", self._on_delete_all_clicked)

        for btn in (
            self.refresh_btn,
            self.add_btn,
            self.edit_btn,
            self.delete_btn,
            self.delete_all_btn,
        ):
            actions.append(btn)
        actions.append(self.status_label)
        self.append(actions)

        # Cookie table (ColumnView)
        self._store = Gio.ListStore(item_type=CookieItem)
        self._selection = Gtk.SingleSelection(model=self._store)
        self._selection.connect("selection-changed", self._on_selection_changed)

        self._column_view = Gtk.ColumnView(model=self._selection)
        self._column_view.set_show_column_separators(True)
        self._column_view.set_show_row_separators(True)
        self._column_view.connect("activate", lambda *_: self._on_edit_clicked())

        columns = [
            ("Name", "name", 130),
            ("Value", "value", 170),
            ("Domain", "domain", 130),
            ("Path", "path", 70),
            ("Expires", "expires", 150),
            ("HttpOnly", "http_only", 75),
            ("Secure", "secure", 65),
            ("SameSite", "same_site", 80),
            ("Session", "session", 70),
        ]
        for title, prop_name, width in columns:
            self._add_column(title, prop_name, width)

        scrolled = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scrolled.set_child(self._column_view)
        self.append(scrolled)

        # Selected cookie detail line
        self._detail_label = Gtk.Label(xalign=0, selectable=True, wrap=True)
        self._detail_label.add_css_class("dim-label")
        self.append(self._detail_label)

        self._update_button_states()

    def _add_column(self, title: str, prop_name: str, fixed_width: int) -> None:
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._on_factory_setup)
        factory.connect("bind", self._on_factory_bind, prop_name)

        col = Gtk.ColumnViewColumn(title=title, factory=factory)
        col.set_fixed_width(fixed_width)
        col.set_resizable(True)
        self._column_view.append_column(col)

    @staticmethod
    def _on_factory_setup(_factory, list_item: Gtk.ListItem) -> None:
        label = Gtk.Label(xalign=0, ellipsize=3)  # PANGO_ELLIPSIZE_END
        label.set_margin_start(4)
        label.set_margin_end(4)
        list_item.set_child(label)

    @staticmethod
    def _on_factory_bind(_factory, list_item: Gtk.ListItem, prop_name: str) -> None:
        label = list_item.get_child()
        item = list_item.get_item()
        label.set_text(str(getattr(item, prop_name, "")))

    def _get_selected_item(self) -> Optional[CookieItem]:
        return self._selection.get_selected_item()

    def _update_button_states(self) -> None:
        has_sel = self._get_selected_item() is not None
        self.edit_btn.set_sensitive(has_sel)
        self.delete_btn.set_sensitive(has_sel)

    def _on_selection_changed(self, *_) -> None:
        self._update_button_states()
        item = self._get_selected_item()
        if item is None:
            self._detail_label.set_text("")
            return
        d = item.raw_data
        self._detail_label.set_text(
            f"Selected: {d['name']}={d['value']} | Domain: {d['domain']} | "
            f"Path: {d['path']} | Expires: {d['expires']} | "
            f"HttpOnly: {d['http_only']} | Secure: {d['secure']} | "
            f"SameSite: {d['same_site']} | Session: {d['is_session']}"
        )

    def refresh(self) -> None:
        uri = self._engine.get_uri()
        if not uri or uri.startswith(("about:", "data:")):
            self._store.remove_all()
            self.status_label.set_text("No website loaded")
            self._detail_label.set_text("")
            self._update_button_states()
            return

        self.status_label.set_text("Loading cookies...")
        self._engine.get_cookies_for_uri(uri, self._on_cookies_loaded)

    def _on_cookies_loaded(self, cookies: list[dict], err: Optional[str]) -> None:
        self._store.remove_all()
        if err:
            self.status_label.set_text(f"Error: {err}")
            return
        for c in cookies:
            self._store.append(CookieItem(c))
        self.status_label.set_text(f"{len(cookies)} cookie(s)")
        self._update_button_states()

    def _on_add_clicked(self, *_) -> None:
        host = self._engine.get_current_host()
        dialog = CookieEditorDialog(self._parent_window, host, self._save_cookie)
        dialog.present()

    def _on_edit_clicked(self, *_) -> None:
        item = self._get_selected_item()
        if item is None:
            return
        dialog = CookieEditorDialog(
            self._parent_window,
            item.domain,
            self._save_cookie,
            existing=item.raw_data,
        )
        dialog.present()

    def _save_cookie(self, payload: dict, existing: Optional[dict]) -> None:
        def _after_save(ok: bool, err: Optional[str]) -> None:
            if not ok or err:
                self.status_label.set_text(f"Save failed: {err or 'unknown error'}")
            self.refresh()

        if existing is not None:
            self._engine.update_cookie(existing["cookie"], payload, _after_save)
        else:
            self._engine.add_cookie(payload, _after_save)

    def _on_delete_clicked(self, *_) -> None:
        item = self._get_selected_item()
        if item is None:
            return

        def _after_delete(ok: bool, err: Optional[str]) -> None:
            if not ok or err:
                self.status_label.set_text(f"Delete failed: {err or 'unknown error'}")
            self.refresh()

        self._engine.delete_cookie(item.raw_data["cookie"], _after_delete)

    def _on_delete_all_clicked(self, *_) -> None:
        uri = self._engine.get_uri()
        if not uri or uri.startswith(("about:", "data:")):
            return

        def _after_clear(ok: bool, err: Optional[str]) -> None:
            if not ok or err:
                self.status_label.set_text(f"Clear failed: {err or 'unknown error'}")
            self.refresh()

        self._engine.delete_all_cookies_for_uri(uri, _after_clear)
