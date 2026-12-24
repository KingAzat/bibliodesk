"""Exécution asynchrone sécurisée pour ne pas figer l'interface Tkinter."""

from __future__ import annotations

import threading
import tkinter as tk
from typing import Any, Callable, Optional


def run_in_background(
    widget: tk.Misc,
    task: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_error: Optional[Callable[[Exception], None]] = None,
) -> None:
    """Lance une tâche (ex: requête MySQL) en thread et rappelle le thread UI via after()."""

    def worker() -> None:
        try:
            result = task()
        except Exception as exc:
            def _handle_err() -> None:
                if widget.winfo_exists() and on_error is not None:
                    on_error(exc)
            try:
                widget.after(0, _handle_err)
            except tk.TclError:
                pass
            return

        def _handle_ok() -> None:
            if widget.winfo_exists():
                on_success(result)

        try:
            widget.after(0, _handle_ok)
        except tk.TclError:
            pass

    threading.Thread(target=worker, daemon=True).start()
