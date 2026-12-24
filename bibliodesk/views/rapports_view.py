"""Vue Rapports et statistiques détaillées avec filtre de période dynamique et export PDF."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk
from typing import Callable

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from controllers.location_controller import LocationController
from database.connection import DatabaseError
from utils.helpers import truncate_text
from utils.security import AuthorizationError
from utils.theme import make_button

PALETTE = [
    COLORS["navy"], COLORS["sage"], COLORS["gold"], COLORS["blue_info"],
    COLORS["purple"], "#5B7083", "#9A6B3E",
]

PERIOD_OPTIONS = [
    ("12 derniers mois", 12),
    ("6 derniers mois", 6),
    ("3 derniers mois", 3),
    ("Ce mois-ci", 1),
    ("Tout l'historique", 0),
]


class RapportsView(tk.Frame):
    """Rapports analytiques filtrables par période avec export PDF."""

    def __init__(
        self,
        parent: tk.Misc,
        location_controller: LocationController,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.loc_ctrl = location_controller
        self.tools = tools_controller
        self.notify = notify
        self._figures: list[Figure] = []
        self._period_map = {lbl: m for lbl, m in PERIOD_OPTIONS}
        self._period_var = tk.StringVar(value=PERIOD_OPTIONS[0][0])
        self._build_shell()
        self.refresh()

    def _build_shell(self) -> None:
        self._wrap = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=16)
        self._wrap.pack(fill="both", expand=True)

        hdr = tk.Frame(self._wrap, bg=COLORS["bg"])
        hdr.pack(fill="x", pady=(0, 12))

        self._summary_var = tk.StringVar(value="")
        tk.Label(hdr, textvariable=self._summary_var, bg=COLORS["bg"], fg=COLORS["navy"], font=(FONT_FAMILY, 10, "bold")).pack(side="left")

        right = tk.Frame(hdr, bg=COLORS["bg"])
        right.pack(side="right")

        tk.Label(right, text="Période :", bg=COLORS["bg"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 6))
        cb = ttk.Combobox(right, textvariable=self._period_var, values=[lbl for lbl, _ in PERIOD_OPTIONS], state="readonly", width=18)
        cb.pack(side="left", padx=(0, 10))
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(right, "Exporter PDF", self._export_pdf, variant="primary", icon_name="pdf_white.png", pady=5).pack(side="left", padx=(0, 6))
        make_button(right, "Actualiser", self.refresh, variant="outline", icon_name="refresh_navy.png", pady=5).pack(side="left")

        self._grid = tk.Frame(self._wrap, bg=COLORS["bg"])
        self._grid.pack(fill="both", expand=True)
        self._grid.columnconfigure(0, weight=1, uniform="rcol")
        self._grid.columnconfigure(1, weight=1, uniform="rcol")
        self._grid.rowconfigure(0, weight=1, uniform="rrow")
        self._grid.rowconfigure(1, weight=1, uniform="rrow")

    def refresh(self) -> None:
        for fig in self._figures:
            plt.close(fig)
        self._figures.clear()
        for w in self._grid.winfo_children():
            w.destroy()

        months = self._period_map.get(self._period_var.get(), 12)
        try:
            stats = self.loc_ctrl.get_admin_dashboard_stats(months=months)
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        total_loc = stats["total_locations"]
        ret_rate = (stats["locations_retournees"] / total_loc * 100.0) if total_loc > 0 else 0.0
        self._summary_var.set(
            f"Emprunts sur la période : {total_loc}  •  Taux de retour : {ret_rate:.1f}%  •  "
            f"Occupation : {stats['taux_occupation']:.1f}%"
        )

        # 1. Top livres
        c1 = self._make_card("Livres les plus empruntés", 0, 0)
        fig1 = Figure(figsize=(5.5, 3.1), dpi=100, facecolor=COLORS["white"])
        ax1 = fig1.add_subplot(111)
        top = stats["top_borrowed_books"]
        if top:
            titles = [truncate_text(d["titre"], 25) for d in reversed(top)]
            vals = [int(d["total_emprunts"]) for d in reversed(top)]
            bars = ax1.barh(titles, vals, color=COLORS["blue_info"], height=0.58)
            for b, v in zip(bars, vals):
                ax1.text(b.get_width() + 0.15, b.get_y() + b.get_height() / 2, str(v), va="center", fontsize=8.5, fontweight="bold")
            ax1.spines["top"].set_visible(False)
            ax1.spines["right"].set_visible(False)
            ax1.set_xlim(0, max(vals) * 1.18 + 1)
            fig1.subplots_adjust(left=0.38, right=0.94, top=0.93, bottom=0.14)
        else:
            ax1.text(0.5, 0.5, "Aucune donnée sur la période", ha="center", va="center", color=COLORS["text_muted"])
            ax1.axis("off")
        self._embed(c1, fig1)

        # 2. Répartition par catégorie
        c2 = self._make_card("Répartition par catégorie", 0, 1)
        fig2 = Figure(figsize=(5.5, 3.1), dpi=100, facecolor=COLORS["white"])
        ax2 = fig2.add_subplot(111)
        cats = stats["books_by_category"]
        if cats:
            labels = [c["categorie"] for c in cats]
            vals = [int(c["total_exemplaires"]) for c in cats]
            cols = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]
            wedges, _, autotexts = ax2.pie(
                vals, autopct=lambda p: f"{p:.0f}%" if p >= 5 else "", startangle=130, colors=cols,
                wedgeprops={"width": 0.48, "edgecolor": COLORS["white"], "linewidth": 1.6}, pctdistance=0.75,
            )
            for at in autotexts:
                at.set_color(COLORS["white"])
                at.set_fontsize(8)
                at.set_fontweight("bold")
            ax2.legend(wedges, [f"{l} ({v})" for l, v in zip(labels, vals)], loc="center left", bbox_to_anchor=(0.95, 0.5), frameon=False, fontsize=8)
            fig2.subplots_adjust(left=0.04, right=0.61, top=0.95, bottom=0.05)
        else:
            ax2.axis("off")
        self._embed(c2, fig2)

        # 3. Évolution mensuelle
        c3 = self._make_card(f"Tendance des emprunts ({self._period_var.get()})", 1, 0)
        fig3 = Figure(figsize=(5.5, 3.1), dpi=100, facecolor=COLORS["white"])
        ax3 = fig3.add_subplot(111)
        m_data = stats["monthly_loans"]
        if m_data:
            m_lbls = [d["label"] for d in m_data]
            m_vals = [int(d["total"]) for d in m_data]
            ax3.plot(m_lbls, m_vals, color=COLORS["sage"], marker="o", linewidth=2.2)
            ax3.fill_between(range(len(m_lbls)), m_vals, color=COLORS["sage"], alpha=0.14)
            ax3.grid(axis="y", linestyle="--", alpha=0.35, color=COLORS["gray"])
            ax3.spines["top"].set_visible(False)
            ax3.spines["right"].set_visible(False)
            ax3.tick_params(axis="x", labelsize=7.5, rotation=28)
            ax3.set_ylim(bottom=0)
            fig3.subplots_adjust(left=0.10, right=0.96, top=0.92, bottom=0.22)
        else:
            ax3.axis("off")
        self._embed(c3, fig3)

        # 4. Statuts
        c4 = self._make_card("Statuts des locations sur la période", 1, 1)
        fig4 = Figure(figsize=(5.5, 3.1), dpi=100, facecolor=COLORS["white"])
        ax4 = fig4.add_subplot(111)
        st_map = stats["loans_by_status"]
        s_lbls = list(st_map.keys())
        s_vals = [int(v) for v in st_map.values()]
        bars4 = ax4.bar(s_lbls, s_vals, color=[COLORS["gold"], COLORS["sage"], COLORS["red"]], width=0.44)
        for b, v in zip(bars4, s_vals):
            ax4.text(b.get_x() + b.get_width() / 2, b.get_height() + max(s_vals, default=1) * 0.02, str(v), ha="center", va="bottom", fontweight="bold", fontsize=9.5)
        ax4.spines["top"].set_visible(False)
        ax4.spines["right"].set_visible(False)
        ax4.grid(axis="y", linestyle="--", alpha=0.3, color=COLORS["gray"])
        ax4.set_ylim(0, max(s_vals, default=1) * 1.18 + 1)
        fig4.subplots_adjust(left=0.12, right=0.96, top=0.90, bottom=0.15)
        self._embed(c4, fig4)

    def _export_pdf(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        months = self._period_map.get(self._period_var.get(), 12) or 12
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le rapport statistique PDF",
            initialfile=f"rapport_statistiques_{stamp}.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            self.tools.generate_library_report_pdf(path, months=months)
            self.notify("Rapport PDF généré avec succès.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _make_card(self, title: str, row: int, col: int) -> tk.Frame:
        card = tk.Frame(self._grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=16, pady=12)
        card.grid(row=row, column=col, sticky="nsew", padx=(0, 12 if col == 0 else 0), pady=(0, 12 if row == 0 else 0))
        tk.Label(card, text=title, bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 11, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        return card

    def _embed(self, card: tk.Frame, fig: Figure) -> None:
        self._figures.append(fig)
        canvas = FigureCanvasTkAgg(fig, master=card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
