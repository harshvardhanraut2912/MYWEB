"""Application startup and clean shutdown lifecycle management."""

from typing import Callable


class AppLifecycle:
    """Tracks shutdown callbacks so background services close cleanly."""

    def __init__(self) -> None:
        self._shutdown_hooks: list[Callable[[], None]] = []

    def register_shutdown_hook(self, hook: Callable[[], None]) -> None:
        self._shutdown_hooks.append(hook)

    def shutdown(self) -> None:
        for hook in reversed(self._shutdown_hooks):
            try:
                hook()
            except Exception:
                pass
