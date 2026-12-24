"""Vue du journal d'audit et traçabilité des opérations sensibles."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk
from typing import Callable

from components.data_table import DataTable
from components.forms import SearchBar
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from database.connection import DatabaseError
from utils.helpers import action_audit_label, format_datetime_fr
from utils.security import AuthorizationError
from utils.theme import make_button


class AuditView(tk.Frame):
    """Consultation et export du journal d'activité administrateur."""

    def __init__(
        self,
        parent: tk.Misc,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.tools = tools_controller
        self.notify = notify
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        card = tk.Frame(self, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=18)
        card.pack(fill="both", expand=True, padx=24, pady=18)

        toolbar = tk.Frame(card, bg=COLORS["white"])
        toolbar.pack(fill="x", pady=(0, 12))

        self.search_bar = SearchBar(toolbar, "Rechercher dans le journal (utilisateur, entité, détail)...", on_search=lambda _q: self.load_logs())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.action_var = tk.StringVar(value="Toutes les actions")
        action_cb = ttk.Combobox(
            toolbar,
            textvariable=self.action_var,
            values=["Toutes les actions", "LOGIN", "CREATE", "UPDATE", "DELETE", "LOAN", "RETURN", "EXTEND", "RESERVE", "IMPORT", "EXPORT", "BACKUP", "RESTORE", "SETTINGS"],
            state="readonly",
            width=19,
        )
        action_cb.pack(side="left", padx=(0, 8))
        action_cb.bind("<<ComboboxSelected>>", lambda _e: self.load_logs())

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png").pack(side="left", padx=(0, 8))
        make_button(toolbar, "Exporter Excel", self._export_audit, variant="sage", icon_name="download_white.png").pack(side="right")

        cols = [
            {"key": "date", "label": "Date & Heure", "width": 140, "anchor": "center", "stretch": False},
            {"key": "utilisateur", "label": "Utilisateur", "width": 165, "anchor": "w"},
            {"key": "action", "label": "Action", "width": 115, "anchor": "center"},
            {"key": "entite", "label": "Module / Entité", "width": 150, "anchor": "w"},
            {"key": "details", "label": "Détails de l'opération", "width": 410, "anchor": "w"},
        ]

        self.table = DataTable(
            card,
            columns=cols,
            page_size=16,
            empty_message="Aucune entrée dans le journal d'audit.",
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        self.load_logs()

    def load_logs(self) -> None:
        act = None if self.action_var.get() == "Toutes les actions" else self.action_var.get()
        try:
            logs = self.tools.list_audit_logs(search=self.search_bar.get(), action=act)
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        rows = []
        for entry in logs:
            a = entry["action"]
            tag = (
                "badge_danger" if a == "DELETE"
                else ("badge_ok" if a in {"CREATE", "RETURN", "BACKUP"}
                else ("badge_info" if a in {"LOAN", "IMPORT", "EXPORT", "RESTORE"}
                else ("badge_warn" if a in {"EXTEND", "RESERVE", "SETTINGS"} else "badge_muted")))
            )
            rows.append(
                {
                    "date": format_datetime_fr(entry["date_action"]),
                    "utilisateur": entry["utilisateur_nom"],
                    "action": action_audit_label(a),
                    "entite": entry["entite"],
                    "details": entry.get("details") or "—",
                    "_tag": tag,
                    "_raw": entry,
                }
            )
        self.table.set_data(rows)

    def _export_audit(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le journal d'audit",
            initialfile=f"audit_bibliodesk_{stamp}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")],
        )
        if not path:
            return
        try:
            cnt = self.tools.export_dataset("audit_logs", path)
            self.notify(f"Journal exporté ({cnt} entrées).", "success")
        except Exception as exc:
            self.notify(str(exc), "error")
