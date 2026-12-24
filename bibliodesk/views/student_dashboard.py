"""Tableau de bord étudiant AAA avec alertes de retard, délai et accès rapide aux réservations."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from components.data_table import DataTable
from components.icons import IconManager
from config import COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from controllers.location_controller import LocationController
from database.connection import DatabaseError
from utils.helpers import format_code, format_date_fr, format_delay_badge, statut_location_label, truncate_text
from utils.theme import make_button


class StudentDashboardView(tk.Frame):
    """Tableau de bord personnel de l'étudiant connecté."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        location_controller: LocationController,
        notify: Callable[[str, str], None],
        on_navigate: Callable[[str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.loc_ctrl = location_controller
        self.notify = notify
        self.on_navigate = on_navigate
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self._wrap = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=18)
        self._wrap.pack(fill="both", expand=True)

        # Bannière d'accueil
        banner = tk.Frame(self._wrap, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=16)
        banner.pack(fill="x", pady=(0, 12))

        user = self.auth.current_user or {}
        tbox = tk.Frame(banner, bg=COLORS["white"])
        tbox.pack(side="left", fill="x", expand=True)
        tk.Label(tbox, text=f"Bonjour, {user.get('prenom', '')} {user.get('nom', '')}", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 14, "bold"), anchor="w").pack(fill="x")
        tk.Label(tbox, text=f"Matricule : {user.get('matricule') or '—'}  •  Consultez le catalogue, réservez et suivez vos échéances.", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(2, 0))

        actions = tk.Frame(banner, bg=COLORS["white"])
        actions.pack(side="right")
        make_button(actions, "Mes réservations", lambda: self.on_navigate("reservations"), variant="outline", pady=7).pack(side="left", padx=(0, 8))
        make_button(actions, "Explorer le catalogue", lambda: self.on_navigate("livres"), variant="primary", pady=7).pack(side="left")

        # Emplacement alerte retard
        self._alert_container = tk.Frame(self._wrap, bg=COLORS["bg"])
        self._alert_container.pack(fill="x")

        # 4 KPIs
        kpi_row = tk.Frame(self._wrap, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 16))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="skpi4")

        self.kpi_vars = {
            "actifs": tk.StringVar(value="0"),
            "retards": tk.StringVar(value="0"),
            "reservations": tk.StringVar(value="0"),
            "total": tk.StringVar(value="0"),
        }
        cards_meta = [
            ("Emprunts en cours", self.kpi_vars["actifs"], "kpi_loans.png", COLORS["blue_info"]),
            ("Emprunts en retard", self.kpi_vars["retards"], "kpi_overdue.png", COLORS["red"]),
            ("Réservations actives", self.kpi_vars["reservations"], "kpi_reservation.png", COLORS["purple"]),
            ("Total historique", self.kpi_vars["total"], "kpi_books.png", COLORS["sage"]),
        ]
        for idx, (title, var, icon_name, accent) in enumerate(cards_meta):
            c = tk.Frame(kpi_row, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"])
            c.grid(row=0, column=idx, sticky="nsew", padx=(0, 12 if idx < 3 else 0))
            tk.Frame(c, bg=accent, height=3).pack(fill="x")
            inner = tk.Frame(c, bg=COLORS["white"], padx=16, pady=14)
            inner.pack(fill="both", expand=True)
            top = tk.Frame(inner, bg=COLORS["white"])
            top.pack(fill="x")
            ico = IconManager.get_icon(icon_name)
            if ico is not None:
                lbl_i = tk.Label(top, image=ico, bg=COLORS["white"])
                lbl_i.image = ico  # type: ignore[attr-defined]
                lbl_i.pack(side="left", padx=(0, 10))
            tk.Label(top, textvariable=var, bg=COLORS["white"], fg=accent, font=(FONT_FAMILY, 22, "bold")).pack(side="left")
            tk.Label(inner, text=title, bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x", pady=(6, 0))

        # Deux tableaux côte à côte
        tables_row = tk.Frame(self._wrap, bg=COLORS["bg"])
        tables_row.pack(fill="both", expand=True)
        tables_row.columnconfigure(0, weight=1, uniform="stbl")
        tables_row.columnconfigure(1, weight=1, uniform="stbl")
        tables_row.rowconfigure(0, weight=1)

        left_card = tk.Frame(tables_row, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=18, pady=14)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(left_card, text="Prochaines dates de retour", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 11, "bold"), anchor="w").pack(fill="x", pady=(0, 10))

        self.due_table = DataTable(
            left_card,
            columns=[
                {"key": "livre", "label": "Livre", "width": 190, "anchor": "w"},
                {"key": "retour_prevu", "label": "Échéance", "width": 95, "anchor": "center"},
                {"key": "delai", "label": "Délai", "width": 110, "anchor": "center"},
                {"key": "statut", "label": "Statut", "width": 85, "anchor": "center"},
            ],
            show_pagination=False,
            empty_message="Aucun emprunt actif actuellement.",
        )
        self.due_table.pack(fill="both", expand=True)

        right_card = tk.Frame(tables_row, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=18, pady=14)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        r_hdr = tk.Frame(right_card, bg=COLORS["white"])
        r_hdr.pack(fill="x", pady=(0, 10))
        tk.Label(r_hdr, text="Mes derniers emprunts", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 11, "bold")).pack(side="left")
        all_link = tk.Label(r_hdr, text="Tout voir →", bg=COLORS["white"], fg=COLORS["blue_info"], font=(FONT_FAMILY, 9, "bold"), cursor="hand2")
        all_link.pack(side="right")
        all_link.bind("<Button-1>", lambda _e: self.on_navigate("locations"))

        self.recent_table = DataTable(
            right_card,
            columns=[
                {"key": "code", "label": "ID", "width": 70, "anchor": "center", "stretch": False},
                {"key": "livre", "label": "Livre", "width": 185, "anchor": "w"},
                {"key": "emprunt", "label": "Emprunté le", "width": 95, "anchor": "center"},
                {"key": "statut", "label": "Statut", "width": 90, "anchor": "center"},
            ],
            show_pagination=False,
            empty_message="Aucun historique d'emprunt.",
        )
        self.recent_table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        try:
            stats = self.loc_ctrl.get_student_dashboard_stats()
        except DatabaseError as exc:
            self.notify(str(exc), "error")
            return

        for w in self._alert_container.winfo_children():
            w.destroy()
        if stats["emprunts_en_retard"] > 0:
            al = tk.Frame(self._alert_container, bg=COLORS["red_light"], highlightthickness=1, highlightbackground=COLORS["red"], padx=14, pady=8)
            al.pack(fill="x", pady=(0, 12))
            ico = IconManager.get_icon("alert_red.png")
            if ico is not None:
                il = tk.Label(al, image=ico, bg=COLORS["red_light"])
                il.image = ico  # type: ignore[attr-defined]
                il.pack(side="left", padx=(0, 10))
            tk.Label(
                al,
                text=f"Vous avez {stats['emprunts_en_retard']} livre(s) en retard. Merci de le(s) rapporter dès que possible.",
                bg=COLORS["red_light"],
                fg=COLORS["red"],
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(side="left")

        self.kpi_vars["actifs"].set(str(stats["emprunts_actifs"]))
        self.kpi_vars["retards"].set(str(stats["emprunts_en_retard"]))
        self.kpi_vars["reservations"].set(str(stats["reservations_actives"]))
        self.kpi_vars["total"].set(str(stats["total_emprunts"]))

        due_rows = []
        for loc in stats["prochaines_echeances"]:
            st = loc["statut"]
            due_rows.append(
                {
                    "livre": truncate_text(loc["livre_titre"], 30),
                    "retour_prevu": format_date_fr(loc["date_retour_prevue"]),
                    "delai": format_delay_badge(loc["date_retour_prevue"], st),
                    "statut": statut_location_label(st),
                    "_tag": "badge_danger" if st == "en_retard" else "badge_ok",
                    "_raw": loc,
                }
            )
        self.due_table.set_data(due_rows)

        recent_rows = []
        for loc in stats["derniers_emprunts"]:
            st = loc["statut"]
            tag = "badge_danger" if st == "en_retard" else ("badge_ok" if st == "en_cours" else "badge_muted")
            recent_rows.append(
                {
                    "code": format_code("LOC", loc["id"]),
                    "livre": truncate_text(loc["livre_titre"], 32),
                    "emprunt": format_date_fr(loc["date_emprunt"]),
                    "statut": statut_location_label(st),
                    "_tag": tag,
                    "_raw": loc,
                }
            )
        self.recent_table.set_data(recent_rows)
