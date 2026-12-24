"""Tableau de bord administrateur AAA avec alertes, actions rapides, 6 KPIs et 4 graphiques."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog
from typing import Callable, Optional

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from components.data_table import DataTable
from components.icons import IconManager
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from controllers.location_controller import LocationController
from database.connection import DatabaseError
from utils.helpers import format_code, format_date_fr, format_delay_badge, statut_location_label, truncate_text
from utils.security import AuthorizationError
from utils.theme import make_button

CHART_PALETTE = [
    COLORS["navy"],
    COLORS["sage"],
    COLORS["gold"],
    COLORS["blue_info"],
    COLORS["purple"],
    "#5B7083",
    "#9A6B3E",
]


class DashboardView(tk.Frame):
    """Tableau de bord exécutif administrateur."""

    def __init__(
        self,
        parent: tk.Misc,
        location_controller: LocationController,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
        on_navigate: Callable[[str], None],
        on_badges_update: Optional[Callable[[int, int], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.loc_ctrl = location_controller
        self.tools = tools_controller
        self.notify = notify
        self.on_navigate = on_navigate
        self.on_badges_update = on_badges_update
        self._figures: list[Figure] = []
        self._build_scrollable_shell()
        self.refresh()

    def _build_scrollable_shell(self) -> None:
        self._canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0, bd=0)
        vsb = tk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._content = tk.Frame(self._canvas, bg=COLORS["bg"], padx=24, pady=16)
        self._win_id = self._canvas.create_window((0, 0), window=self._content, anchor="nw")
        self._content.bind("<Configure>", lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(self._win_id, width=e.width))
        self._canvas.bind_all("<MouseWheel>", self._on_mousewheel, add="+")

    def _on_mousewheel(self, event) -> None:
        if not self.winfo_ismapped():
            return
        try:
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
            pass

    def _clear_figures(self) -> None:
        for fig in self._figures:
            plt.close(fig)
        self._figures.clear()

    def refresh(self) -> None:
        self._clear_figures()
        for w in self._content.winfo_children():
            w.destroy()

        try:
            stats = self.loc_ctrl.get_admin_dashboard_stats(months=12)
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        if self.on_badges_update:
            self.on_badges_update(stats["locations_en_retard"], stats["reservations_en_attente"])

        # Barre d'actions rapides
        top_row = tk.Frame(self._content, bg=COLORS["bg"])
        top_row.pack(fill="x", pady=(0, 12))

        tk.Label(
            top_row,
            text=f"Activité du mois : {stats['emprunts_ce_mois']} emprunt(s)  •  Taux d'occupation : {stats['taux_occupation']:.1f}%",
            bg=COLORS["bg"],
            fg=COLORS["text_secondary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left")

        quick = tk.Frame(top_row, bg=COLORS["bg"])
        quick.pack(side="right")
        make_button(quick, "Nouvelle location", lambda: self.on_navigate("locations"), variant="info", icon_name="plus_white.png", pady=5, font_size=8).pack(side="left", padx=(0, 6))
        make_button(quick, "Importer données", lambda: self.on_navigate("import_export"), variant="sage", icon_name="upload_white.png", pady=5, font_size=8).pack(side="left", padx=(0, 6))
        make_button(quick, "Rapport PDF", self._export_quick_pdf, variant="primary", icon_name="pdf_white.png", pady=5, font_size=8).pack(side="left", padx=(0, 6))
        make_button(quick, "Actualiser", self.refresh, variant="outline", icon_name="refresh_navy.png", pady=5, font_size=8).pack(side="left")

        # Bannière d'alerte retards / réservations en attente
        if stats["locations_en_retard"] > 0 or stats["reservations_en_attente"] > 0:
            alert_bar = tk.Frame(
                self._content,
                bg=COLORS["red_light"] if stats["locations_en_retard"] > 0 else COLORS["gold_light"],
                highlightthickness=1,
                highlightbackground=COLORS["red"] if stats["locations_en_retard"] > 0 else COLORS["gold"],
                padx=14,
                pady=9,
            )
            alert_bar.pack(fill="x", pady=(0, 14))

            ico = IconManager.get_icon("alert_red.png" if stats["locations_en_retard"] > 0 else "alert_gold.png")
            if ico is not None:
                il = tk.Label(alert_bar, image=ico, bg=alert_bar.cget("bg"))
                il.image = ico  # type: ignore[attr-defined]
                il.pack(side="left", padx=(0, 10))

            parts = []
            if stats["locations_en_retard"] > 0:
                parts.append(f"{stats['locations_en_retard']} emprunt(s) en retard")
            if stats["reservations_en_attente"] > 0:
                parts.append(f"{stats['reservations_en_attente']} réservation(s) en attente de validation")
            tk.Label(
                alert_bar,
                text="Attention : " + "  •  ".join(parts) + ".",
                bg=alert_bar.cget("bg"),
                fg=COLORS["red"] if stats["locations_en_retard"] > 0 else COLORS["gold_text"],
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(side="left")

            if stats["locations_en_retard"] > 0:
                link = tk.Label(alert_bar, text="Traiter les retards →", bg=alert_bar.cget("bg"), fg=COLORS["red"], font=(FONT_FAMILY, 9, "bold"), cursor="hand2")
                link.pack(side="right")
                link.bind("<Button-1>", lambda _e: self.on_navigate("locations"))

        # 6 cartes KPI avec bandeau coloré supérieur
        kpi_grid = tk.Frame(self._content, bg=COLORS["bg"])
        kpi_grid.pack(fill="x", pady=(0, 16))
        for i in range(6):
            kpi_grid.columnconfigure(i, weight=1, uniform="kpi6")

        kpis = [
            ("Total livres", str(stats["total_livres"]), f"{stats['total_titres']} titres", "kpi_books.png", COLORS["blue_info"], "livres"),
            ("Disponibles", str(stats["livres_disponibles"]), "En rayon", "kpi_available.png", COLORS["sage"], "livres"),
            ("Étudiants", str(stats["total_etudiants"]), "Inscrits", "kpi_students.png", COLORS["navy"], "etudiants"),
            ("En cours", str(stats["locations_en_cours"]), "Actifs", "kpi_loans.png", COLORS["gold"], "locations"),
            ("En retard", str(stats["locations_en_retard"]), "À relancer", "kpi_overdue.png", COLORS["red"], "locations"),
            ("Réservations", str(stats["reservations_en_attente"]), "En attente", "kpi_reservation.png", COLORS["purple"], "reservations"),
        ]
        for idx, (label, val, sub, icon_name, accent, nav_target) in enumerate(kpis):
            card = tk.Frame(kpi_grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], cursor="hand2")
            card.grid(row=0, column=idx, sticky="nsew", padx=(0, 10 if idx < 5 else 0))
            tk.Frame(card, bg=accent, height=3).pack(fill="x")

            inner = tk.Frame(card, bg=COLORS["white"], padx=14, pady=12)
            inner.pack(fill="both", expand=True)

            top_l = tk.Frame(inner, bg=COLORS["white"])
            top_l.pack(fill="x")
            ico = IconManager.get_icon(icon_name)
            if ico is not None:
                lbl_i = tk.Label(top_l, image=ico, bg=COLORS["white"])
                lbl_i.image = ico  # type: ignore[attr-defined]
                lbl_i.pack(side="left", padx=(0, 8))
            tk.Label(top_l, text=val, bg=COLORS["white"], fg=accent, font=(FONT_FAMILY, 20, "bold")).pack(side="left")

            tk.Label(inner, text=label, bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(6, 0))
            tk.Label(inner, text=sub, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 8), anchor="w").pack(fill="x")

            card.bind("<Button-1>", lambda _e, t=nav_target: self.on_navigate(t))
            inner.bind("<Button-1>", lambda _e, t=nav_target: self.on_navigate(t))

        # Graphiques rangée 1
        r1 = tk.Frame(self._content, bg=COLORS["bg"])
        r1.pack(fill="x", pady=(0, 14))
        r1.columnconfigure(0, weight=1, uniform="ch1")
        r1.columnconfigure(1, weight=1, uniform="ch1")
        self._render_category_chart(r1, stats["books_by_category"], 0)
        self._render_monthly_chart(r1, stats["monthly_loans"], 1)

        # Graphiques rangée 2
        r2 = tk.Frame(self._content, bg=COLORS["bg"])
        r2.pack(fill="x", pady=(0, 14))
        r2.columnconfigure(0, weight=1, uniform="ch2")
        r2.columnconfigure(1, weight=1, uniform="ch2")
        self._render_top_books_chart(r2, stats["top_borrowed_books"], 0)
        self._render_status_chart(r2, stats["loans_by_status"], 1)

        # Dernières locations
        recent_card = tk.Frame(self._content, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=18, pady=14)
        recent_card.pack(fill="x", pady=(0, 10))

        hdr = tk.Frame(recent_card, bg=COLORS["white"])
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text="Dernières locations enregistrées", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 11, "bold")).pack(side="left")
        link_all = tk.Label(hdr, text="Voir tout l'historique →", bg=COLORS["white"], fg=COLORS["blue_info"], font=(FONT_FAMILY, 9, "bold"), cursor="hand2")
        link_all.pack(side="right")
        link_all.bind("<Button-1>", lambda _e: self.on_navigate("locations"))

        tbl = DataTable(
            recent_card,
            columns=[
                {"key": "code", "label": "ID", "width": 75, "anchor": "center", "stretch": False},
                {"key": "etudiant", "label": "Étudiant", "width": 200, "anchor": "w"},
                {"key": "livre", "label": "Livre", "width": 240, "anchor": "w"},
                {"key": "emprunt", "label": "Emprunt", "width": 100, "anchor": "center"},
                {"key": "prevue", "label": "Échéance", "width": 100, "anchor": "center"},
                {"key": "delai", "label": "Délai", "width": 115, "anchor": "center"},
                {"key": "statut", "label": "Statut", "width": 95, "anchor": "center"},
            ],
            show_pagination=False,
            empty_message="Aucune location récente.",
        )
        tbl.configure(height=280)
        tbl.pack(fill="x")

        rows = []
        for loc in stats["recent_loans"]:
            st = loc["statut"]
            tag = "badge_danger" if st == "en_retard" else ("badge_ok" if st == "en_cours" else "badge_muted")
            rows.append(
                {
                    "code": format_code("LOC", loc["id"]),
                    "etudiant": f"{loc['etudiant_prenom']} {loc['etudiant_nom']}",
                    "livre": truncate_text(loc["livre_titre"], 40),
                    "emprunt": format_date_fr(loc["date_emprunt"]),
                    "prevue": format_date_fr(loc["date_retour_prevue"]),
                    "delai": format_delay_badge(loc["date_retour_prevue"], st, loc["date_retour_effective"]),
                    "statut": statut_location_label(st),
                    "_tag": tag,
                    "_raw": loc,
                }
            )
        tbl.set_data(rows)

    def _export_quick_pdf(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Enregistrer le rapport PDF",
            initialfile=f"rapport_bibliodesk_{stamp}.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            self.tools.generate_library_report_pdf(path, months=12)
            self.notify("Rapport PDF généré avec succès.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _chart_card(self, parent: tk.Misc, title: str, col: int) -> tk.Frame:
        card = tk.Frame(parent, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=16, pady=12)
        card.grid(row=0, column=col, sticky="nsew", padx=(0, 12 if col == 0 else 0))
        tk.Label(card, text=title, bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 11, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        return card

    def _embed(self, card: tk.Frame, fig: Figure) -> None:
        self._figures.append(fig)
        canvas = FigureCanvasTkAgg(fig, master=card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _render_category_chart(self, parent: tk.Misc, data: list[dict], col: int) -> None:
        card = self._chart_card(parent, "Répartition des livres par catégorie", col)
        fig = Figure(figsize=(5.4, 3.0), dpi=100, facecolor=COLORS["white"])
        ax = fig.add_subplot(111)
        if not data:
            ax.text(0.5, 0.5, "Aucune donnée", ha="center", va="center", color=COLORS["text_muted"])
            ax.axis("off")
        else:
            labels = [d["categorie"] for d in data]
            vals = [int(d["total_exemplaires"]) for d in data]
            cols = [CHART_PALETTE[i % len(CHART_PALETTE)] for i in range(len(labels))]
            wedges, _, autotexts = ax.pie(
                vals, autopct=lambda p: f"{p:.0f}%" if p >= 5 else "", startangle=140, colors=cols,
                wedgeprops={"width": 0.46, "edgecolor": COLORS["white"], "linewidth": 1.6}, pctdistance=0.76,
            )
            for at in autotexts:
                at.set_color(COLORS["white"])
                at.set_fontsize(7.5)
                at.set_fontweight("bold")
            ax.legend(wedges, [f"{l} ({v})" for l, v in zip(labels, vals)], loc="center left", bbox_to_anchor=(0.95, 0.5), frameon=False, fontsize=8)
            fig.subplots_adjust(left=0.04, right=0.61, top=0.95, bottom=0.05)
        self._embed(card, fig)

    def _render_monthly_chart(self, parent: tk.Misc, data: list[dict], col: int) -> None:
        card = self._chart_card(parent, "Évolution mensuelle des emprunts (12 mois)", col)
        fig = Figure(figsize=(5.4, 3.0), dpi=100, facecolor=COLORS["white"])
        ax = fig.add_subplot(111)
        lbls = [d["label"] for d in data]
        vals = [int(d["total"]) for d in data]
        ax.plot(lbls, vals, color=COLORS["blue_info"], marker="o", linewidth=2.2, markersize=5)
        ax.fill_between(range(len(lbls)), vals, color=COLORS["blue_info"], alpha=0.12)
        ax.grid(axis="y", linestyle="--", alpha=0.35, color=COLORS["gray"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(axis="x", labelsize=7.5, rotation=28)
        ax.tick_params(axis="y", labelsize=8)
        ax.set_ylim(bottom=0)
        fig.subplots_adjust(left=0.10, right=0.96, top=0.92, bottom=0.23)
        self._embed(card, fig)

    def _render_top_books_chart(self, parent: tk.Misc, data: list[dict], col: int) -> None:
        card = self._chart_card(parent, "Livres les plus empruntés", col)
        fig = Figure(figsize=(5.4, 3.0), dpi=100, facecolor=COLORS["white"])
        ax = fig.add_subplot(111)
        if not data:
            ax.text(0.5, 0.5, "Aucun emprunt", ha="center", va="center", color=COLORS["text_muted"])
            ax.axis("off")
        else:
            titles = [truncate_text(d["titre"], 24) for d in reversed(data)]
            cnts = [int(d["total_emprunts"]) for d in reversed(data)]
            bars = ax.barh(titles, cnts, color=COLORS["navy"], height=0.58)
            for bar, c in zip(bars, cnts):
                ax.text(bar.get_width() + 0.25, bar.get_y() + bar.get_height() / 2, str(c), va="center", fontsize=8.5, fontweight="bold")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(axis="x", linestyle="--", alpha=0.3, color=COLORS["gray"])
            ax.tick_params(axis="both", labelsize=8)
            ax.set_xlim(0, max(cnts) * 1.18 + 1)
            fig.subplots_adjust(left=0.36, right=0.94, top=0.93, bottom=0.14)
        self._embed(card, fig)

    def _render_status_chart(self, parent: tk.Misc, status_map: dict[str, int], col: int) -> None:
        card = self._chart_card(parent, "Comparaison des statuts de location", col)
        fig = Figure(figsize=(5.4, 3.0), dpi=100, facecolor=COLORS["white"])
        ax = fig.add_subplot(111)
        lbls = list(status_map.keys())
        vals = [int(v) for v in status_map.values()]
        bars = ax.bar(lbls, vals, color=[COLORS["gold"], COLORS["sage"], COLORS["red"]], width=0.45)
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(vals, default=1) * 0.02, str(v), ha="center", va="bottom", fontsize=9.5, fontweight="bold")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.3, color=COLORS["gray"])
        ax.set_ylim(0, max(vals, default=1) * 1.18 + 1)
        fig.subplots_adjust(left=0.12, right=0.96, top=0.90, bottom=0.15)
        self._embed(card, fig)
