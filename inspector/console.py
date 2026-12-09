"""JavaScript Console tab for the built-in Inspector."""

import json
from typing import Any, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from browser.engine import BrowserEngine


class ConsoleInspector(Gtk.Box):
    """Interactive JavaScript console using WebKitWebView.evaluate_javascript."""

    def __init__(self, engine: BrowserEngine) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._engine = engine

        self.set_margin_top(6)
        self.set_margin_bottom(6)
        self.set_margin_start(6)
        self.set_margin_end(6)

        self._output_buffer = Gtk.TextBuffer()
        self._output_view = Gtk.TextView(buffer=self._output_buffer)
        self._output_view.set_editable(False)
        self._output_view.set_cursor_visible(False)
        self._output_view.set_monospace(True)
        self._output_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)

        scrolled = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scrolled.set_child(self._output_view)
        self.append(scrolled)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._input_entry = Gtk.Entry(hexpand=True)
        self._input_entry.set_placeholder_text("Enter JavaScript (e.g. document.title)...")
        self._input_entry.connect("activate", lambda *_: self._execute())

        exec_btn = Gtk.Button(label="Execute")
        exec_btn.connect("clicked", lambda *_: self._execute())

        clear_btn = Gtk.Button(label="Clear")
        clear_btn.connect("clicked", lambda *_: self._output_buffer.set_text(""))

        input_row.append(self._input_entry)
        input_row.append(exec_btn)
        input_row.append(clear_btn)
        self.append(input_row)

    def _append_line(self, text: str) -> None:
        end_iter = self._output_buffer.get_end_iter()
        if self._output_buffer.get_char_count() > 0:
            self._output_buffer.insert(end_iter, "\n")
            end_iter = self._output_buffer.get_end_iter()
        self._output_buffer.insert(end_iter, text)

    def _execute(self) -> None:
        code = self._input_entry.get_text().strip()
        if not code:
            return
        self._append_line(f"> {code}")
        self._input_entry.set_text("")

        def _on_result(result: Any, err: Optional[str]) -> None:
            if err:
                self._append_line(f"Error: {err}")
            else:
                formatted = (
                    json.dumps(result, indent=2)
                    if isinstance(result, (dict, list))
                    else str(result)
                )
                self._append_line(f"< {formatted}")

        self._engine.evaluate_javascript(code, _on_result)
