"""Vue de configuration générale et règles métier de la bibliothèque."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from components.forms import LabeledEntry
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from database.connection import DatabaseError
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class ParametresView(tk.Frame):
    """Gestion des règles de prêt, quotas et identité de la bibliothèque (pour les PDF)."""

    def __init__(
        self,
        parent: tk.Misc,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.tools = tools_controller
        self.notify = notify
        self._fields: dict[str, LabeledEntry] = {}
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        wrap = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=20)
        wrap.pack(fill="both", expand=True)

        grid = tk.Frame(wrap, bg=COLORS["bg"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="cfg")
        grid.columnconfigure(1, weight=1, uniform="cfg")

        # Carte 1 : Règles de prêt & quotas
        c1 = tk.Frame(grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=24, pady=20)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Frame(c1, bg=COLORS["navy"], height=3).pack(fill="x", pady=(0, 12))
        tk.Label(c1, text="Règles de prêt et quotas", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 12, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        tk.Label(c1, text="Ces paramètres s'appliquent immédiatement aux nouveaux emprunts et réservations.", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(0, 14))

        for key, label in [
            ("duree_emprunt_jours", "Durée standard d'un emprunt (jours)"),
            ("max_emprunts_etudiant", "Quota maximal d'emprunts simultanés par étudiant"),
            ("duree_prolongation_jours", "Durée d'une prolongation en 1 clic (jours)"),
            ("duree_reservation_jours", "Validité d'une réservation avant expiration (jours)"),
        ]:
            f = LabeledEntry(c1, label, required=True)
            f.pack(fill="x", pady=6)
            self._fields[key] = f

        # Carte 2 : Identité de la bibliothèque (utilisée sur les exports PDF)
        c2 = tk.Frame(grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=24, pady=20)
        c2.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        tk.Frame(c2, bg=COLORS["gold"], height=3).pack(fill="x", pady=(0, 12))
        tk.Label(c2, text="Identité de la bibliothèque", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 12, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        tk.Label(c2, text="Informations affichées dans l'en-tête des rapports PDF, reçus et relances.", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(0, 14))

        for key, label, req in [
            ("nom_bibliotheque", "Nom officiel de la bibliothèque", True),
            ("email_contact", "Email de contact", False),
            ("telephone_contact", "Téléphone", False),
            ("adresse_bibliotheque", "Adresse / Campus", False),
        ]:
            f = LabeledEntry(c2, label, required=req)
            f.pack(fill="x", pady=6)
            self._fields[key] = f

        footer = tk.Frame(wrap, bg=COLORS["bg"], pady=18)
        footer.pack(fill="x")
        make_button(
            footer,
            "Enregistrer les paramètres",
            self._save,
            variant="primary",
            icon_name="check_white.png",
            padx=22,
            pady=9,
            font_size=10,
        ).pack(side="right")

    def refresh(self) -> None:
        try:
            settings = self.tools.get_settings()
        except DatabaseError as exc:
            self.notify(str(exc), "error")
            return
        for key, field in self._fields.items():
            field.set(settings.get(key, ""))

    def _save(self) -> None:
        updates = {key: field.get() for key, field in self._fields.items()}
        try:
            self.tools.update_settings(updates)
            self.notify("Paramètres enregistrés avec succès.", "success")
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
