"""Thread-safe bridge from FastAPI worker threads to the GTK main loop."""

from concurrent.futures import Future
from typing import Any, Callable

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib


def run_sync_on_gtk(fn: Callable[[], Any], timeout: float = 10.0) -> Any:
    """Run a synchronous callable on the GTK main loop and return its result."""
    future: Future = Future()

    def _wrapper() -> bool:
        try:
            future.set_result(fn())
        except Exception as exc:
            future.set_exception(exc)
        return False

    GLib.idle_add(_wrapper)
    return future.result(timeout=timeout)


def run_async_on_gtk(
    starter: Callable[[Callable[[Any, Any], None]], None],
    timeout: float = 15.0,
) -> Any:
    """Schedule an async GTK/WebKit operation on the main loop and await its callback."""
    future: Future = Future()

    def _on_done(result: Any, err: Any) -> None:
        if not future.done():
            if err:
                future.set_exception(RuntimeError(str(err)))
            else:
                future.set_result(result)

    def _wrapper() -> bool:
        try:
            starter(_on_done)
        except Exception as exc:
            if not future.done():
                future.set_exception(exc)
        return False

    GLib.idle_add(_wrapper)
    return future.result(timeout=timeout)
