"""Vue AAA de gestion des locations (délai visuel, prolongation, reçus & relances PDF)."""

from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, ttk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledEntry, SearchBar, SearchableSelector
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from controllers.auth_controller import AuthController
from controllers.livre_controller import LivreController
from controllers.location_controller import LocationController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseError
from utils.helpers import (
    format_code,
    format_date_fr,
    format_delay_badge,
    statut_location_label,
    truncate_text,
)
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class LocationsView(tk.Frame):
    """Gestion des emprunts, retours, prolongations, reçus et relances PDF."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        location_controller: LocationController,
        livre_controller: LivreController,
        utilisateur_controller: UtilisateurController,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.loc_ctrl = location_controller
        self.livre_ctrl = livre_controller
        self.user_ctrl = utilisateur_controller
        self.tools = tools_controller
        self.notify = notify
        self.on_data_changed = on_data_changed
        self._student_label_to_id: dict[str, Optional[int]] = {"Tous les étudiants": None}
        self._build_ui()
        self.refresh()

    def focus_search(self) -> None:
        self.search_bar.focus_input()

    def _build_ui(self) -> None:
        is_admin = self.auth.is_admin()
        card = tk.Frame(self, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=16)
        card.pack(fill="both", expand=True, padx=24, pady=18)

        toolbar = tk.Frame(card, bg=COLORS["white"])
        toolbar.pack(fill="x", pady=(0, 12))

        self.search_bar = SearchBar(toolbar, "Rechercher une location, un étudiant ou un livre...", on_search=lambda _q: self.load_locations())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.statut_var = tk.StringVar(value="Tous les statuts")
        st_cb = ttk.Combobox(toolbar, textvariable=self.statut_var, values=["Tous les statuts", "En cours", "Retourné", "En retard"], state="readonly", width=15)
        st_cb.pack(side="left", padx=(0, 6))
        st_cb.bind("<<ComboboxSelected>>", lambda _e: self.load_locations())

        self.student_filter_var = tk.StringVar(value="Tous les étudiants")
        self.student_combo: Optional[ttk.Combobox] = None
        if is_admin:
            self.student_combo = ttk.Combobox(toolbar, textvariable=self.student_filter_var, state="readonly", width=21)
            self.student_combo.pack(side="left", padx=(0, 6))
            self.student_combo.bind("<<ComboboxSelected>>", lambda _e: self.load_locations())

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png", padx=10).pack(side="left", padx=(0, 6))

        if is_admin:
            make_button(toolbar, "Relances PDF", self._export_all_overdue_pdf, variant="outline", icon_name="pdf_navy.png", padx=10).pack(side="left", padx=(0, 6))
            make_button(toolbar, "Excel", self._export_excel, variant="sage", icon_name="download_white.png", padx=10).pack(side="left", padx=(0, 6))
            make_button(toolbar, "Nouvelle location", self._open_new_loan_dialog, variant="info", icon_name="plus_white.png", padx=13).pack(side="right")

        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_var = tk.StringVar(value="Sélectionnez une location dans le tableau.")
        tk.Label(action_bar, textvariable=self.sel_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        self.btn_return: Optional[tk.Button] = None
        self.btn_extend: Optional[tk.Button] = None
        self.btn_receipt: Optional[tk.Button] = None
        self.btn_edit: Optional[tk.Button] = None
        self.btn_delete: Optional[tk.Button] = None

        if is_admin:
            btn_box = tk.Frame(action_bar, bg=COLORS["white"])
            btn_box.pack(side="right")
            self.btn_return = make_button(btn_box, "Retourner", self._return_selected, variant="sage", icon_name="check_white.png", pady=4, state="disabled")
            self.btn_return.pack(side="left", padx=(0, 6))
            self.btn_extend = make_button(btn_box, "Prolonger", self._extend_selected, variant="gold", icon_name="extend_navy.png", pady=4, state="disabled")
            self.btn_extend.pack(side="left", padx=(0, 6))
            self.btn_receipt = make_button(btn_box, "Reçu PDF", self._export_receipt_pdf, variant="outline", icon_name="pdf_navy.png", pady=4, state="disabled")
            self.btn_receipt.pack(side="left", padx=(0, 6))
            self.btn_edit = make_button(btn_box, "Modifier", self._edit_selected, variant="info", icon_name="edit_white.png", pady=4, state="disabled")
            self.btn_edit.pack(side="left", padx=(0, 6))
            self.btn_delete = make_button(btn_box, "Supprimer", self._delete_selected, variant="danger", icon_name="trash_white.png", pady=4, state="disabled")
            self.btn_delete.pack(side="left")

        columns = [
            {"key": "code", "label": "ID", "width": 75, "anchor": "center", "stretch": False},
            {"key": "etudiant", "label": "Étudiant", "width": 190, "anchor": "w"},
            {"key": "livre", "label": "Livre", "width": 220, "anchor": "w"},
            {"key": "date_emprunt", "label": "Emprunt", "width": 95, "anchor": "center"},
            {"key": "retour_prevu", "label": "Échéance", "width": 95, "anchor": "center"},
            {"key": "retour_effectif", "label": "Retourné le", "width": 95, "anchor": "center"},
            {"key": "delai", "label": "Délai", "width": 115, "anchor": "center"},
            {"key": "statut", "label": "Statut", "width": 90, "anchor": "center"},
        ]

        self.table = DataTable(
            card,
            columns=columns,
            on_select=self._on_select,
            on_double_click=lambda _r: self._edit_selected() if self.auth.is_admin() else None,
            context_menu_builder=self._build_context_menu if is_admin else None,
            empty_message="Aucune location enregistrée.",
        )
        self.table.pack(fill="both", expand=True)

    def _build_context_menu(self, row: dict):
        loc = row["_raw"]
        is_active = loc["statut"] in {"en_cours", "en_retard"}
        items: list = []
        if is_active:
            items.append(("Enregistrer le retour", self._return_selected))
            items.append(("Prolonger l'échéance", self._extend_selected))
            items.append(("Modifier les dates", self._edit_selected))
        items.append(("Générer reçu PDF", self._export_receipt_pdf))
        if loc["statut"] == "en_retard":
            items.append(("Avis de relance PDF", self._export_single_overdue_pdf))
        if not is_active:
            items.append(None)
            items.append(("Supprimer l'archive", self._delete_selected))
        return items

    def refresh(self) -> None:
        if self.auth.is_admin():
            try:
                students = self.user_ctrl.list_students()
                self._student_label_to_id = {"Tous les étudiants": None}
                vals = ["Tous les étudiants"]
                for s in students:
                    lbl = f"{s.get('matricule', '')} — {s['prenom']} {s['nom']}"
                    self._student_label_to_id[lbl] = s["id"]
                    vals.append(lbl)
                if self.student_combo is not None:
                    self.student_combo.configure(values=vals)
                    if self.student_filter_var.get() not in self._student_label_to_id:
                        self.student_filter_var.set("Tous les étudiants")
            except (DatabaseError, AuthorizationError) as exc:
                self.notify(str(exc), "error")
        self.load_locations()

    def load_locations(self) -> None:
        st_map = {"En cours": "en_cours", "Retourné": "retourne", "En retard": "en_retard"}
        statut = st_map.get(self.statut_var.get())
        uid = self._student_label_to_id.get(self.student_filter_var.get()) if self.auth.is_admin() else None

        try:
            loans = self.loc_ctrl.list_locations(search=self.search_bar.get(), statut=statut, utilisateur_id=uid)
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        rows = []
        for loc in loans:
            st = loc["statut"]
            tag = "badge_danger" if st == "en_retard" else ("badge_ok" if st == "en_cours" else "badge_muted")
            rows.append(
                {
                    "code": format_code("LOC", loc["id"]),
                    "etudiant": f"{loc['etudiant_prenom']} {loc['etudiant_nom']} ({loc.get('etudiant_matricule') or ''})",
                    "livre": truncate_text(loc["livre_titre"], 36),
                    "date_emprunt": format_date_fr(loc["date_emprunt"]),
                    "retour_prevu": format_date_fr(loc["date_retour_prevue"]),
                    "retour_effectif": format_date_fr(loc["date_retour_effective"]),
                    "delai": format_delay_badge(loc["date_retour_prevue"], st, loc["date_retour_effective"]),
                    "statut": statut_location_label(st),
                    "_tag": tag,
                    "_raw": loc,
                }
            )
        self.table.set_data(rows)

    def _on_select(self, row: Optional[dict]) -> None:
        if not self.auth.is_admin():
            self.sel_var.set(
                f"{format_code('LOC', row['_raw']['id'])} — {row['_raw']['livre_titre']}" if row else "Sélectionnez une location."
            )
            return

        if not row:
            for b in (self.btn_return, self.btn_extend, self.btn_receipt, self.btn_edit, self.btn_delete):
                if b is not None:
                    b.configure(state="disabled")
            self.sel_var.set("Sélectionnez une location dans le tableau.")
            return

        loc = row["_raw"]
        is_active = loc["statut"] in {"en_cours", "en_retard"}
        self.btn_return.configure(state="normal" if is_active else "disabled")  # type: ignore[union-attr]
        self.btn_extend.configure(state="normal" if is_active else "disabled")  # type: ignore[union-attr]
        self.btn_receipt.configure(state="normal")  # type: ignore[union-attr]
        self.btn_edit.configure(state="normal" if is_active else "disabled")  # type: ignore[union-attr]
        self.btn_delete.configure(state="normal" if not is_active else "disabled")  # type: ignore[union-attr]
        self.sel_var.set(f"{format_code('LOC', loc['id'])} — {loc['etudiant_prenom']} {loc['etudiant_nom']} | {loc['livre_titre']}")

    def _open_new_loan_dialog(self) -> None:
        try:
            students = self.user_ctrl.list_students(statut="actif")
            books = self.livre_ctrl.list_books(availability="disponible")
            default_days = self.loc_ctrl.get_default_loan_days()
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return
        if not students or not books:
            self.notify("Vérifiez qu'il existe au moins un étudiant actif et un livre disponible.", "warning")
            return

        dlg = ModalDialog(self, "Enregistrer un nouvel emprunt", width=560, height=580)
        student_sel = SearchableSelector(
            dlg.body, "Étudiant (tapez pour filtrer)",
            options=[(f"{s.get('matricule')} — {s['prenom']} {s['nom']}", s["id"]) for s in students],
            required=True, list_height=4,
        )
        student_sel.pack(fill="x", pady=(0, 8))

        book_sel = SearchableSelector(
            dlg.body, "Livre disponible (tapez pour filtrer)",
            options=[(f"[{b['quantite_disponible']} dispo.] {b['titre']} — {b['auteur']}", b["id"]) for b in books],
            required=True, list_height=5,
        )
        book_sel.pack(fill="x", pady=(0, 8))

        today = date.today()
        due = today + timedelta(days=default_days)
        drow = tk.Frame(dlg.body, bg=COLORS["white"])
        drow.pack(fill="x")
        drow.columnconfigure(0, weight=1, uniform="d")
        drow.columnconfigure(1, weight=1, uniform="d")
        d_emp_f = LabeledEntry(drow, "Date d'emprunt (JJ/MM/AAAA)", required=True, initial=today.strftime("%d/%m/%Y"))
        d_emp_f.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        d_prev_f = LabeledEntry(drow, "Retour prévu (JJ/MM/AAAA)", required=True, initial=due.strftime("%d/%m/%Y"))
        d_prev_f.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        def submit() -> None:
            dlg.clear_error()
            sid, bid = student_sel.get_value(), book_sel.get_value()
            if sid is None or bid is None:
                dlg.set_error("Sélectionnez un étudiant et un livre.")
                return
            try:
                self.loc_ctrl.create_location(utilisateur_id=int(sid), livre_id=int(bid), date_emprunt=d_emp_f.get(), date_retour_prevue=d_prev_f.get())  # type: ignore[arg-type]
                dlg.destroy()
                self.notify("Emprunt enregistré avec succès.", "success")
                self.refresh()
                if self.on_data_changed:
                    self.on_data_changed()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Valider l'emprunt", on_submit=submit)

    def _extend_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        ext_days = int(self.tools.get_settings().get("duree_prolongation_jours", "7"))
        if not confirm_dialog(
            self,
            f"Prolonger l'emprunt {format_code('LOC', loc['id'])} (« {loc['livre_titre']} ») de {ext_days} jour(s) ?",
            title="Prolongation d'emprunt",
            danger=False,
        ):
            return
        try:
            self.loc_ctrl.extend_location(loc["id"], extra_days=ext_days)
            self.notify(f"Échéance prolongée de {ext_days} jours.", "success")
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _edit_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        if loc["statut"] == "retourne":
            self.notify("Une location déjà retournée ne peut plus être modifiée.", "info")
            return
        dlg = ModalDialog(self, f"Modifier la location {format_code('LOC', loc['id'])}", width=480, height=330)
        tk.Label(dlg.body, text=f"Étudiant : {loc['etudiant_prenom']} {loc['etudiant_nom']}\nLivre : {loc['livre_titre']}", bg=COLORS["surface_alt"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold"), justify="left", anchor="w", padx=12, pady=10).pack(fill="x", pady=(0, 12))
        d_emp_f = LabeledEntry(dlg.body, "Date d'emprunt (JJ/MM/AAAA)", required=True, initial=format_date_fr(loc["date_emprunt"]))
        d_emp_f.pack(fill="x", pady=(0, 10))
        d_prev_f = LabeledEntry(dlg.body, "Date de retour prévue (JJ/MM/AAAA)", required=True, initial=format_date_fr(loc["date_retour_prevue"]))
        d_prev_f.pack(fill="x")

        def submit() -> None:
            dlg.clear_error()
            try:
                self.loc_ctrl.update_location(loc["id"], d_emp_f.get(), d_prev_f.get())
                dlg.destroy()
                self.notify("Location mise à jour.", "success")
                self.refresh()
                if self.on_data_changed:
                    self.on_data_changed()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Mettre à jour", on_submit=submit)

    def _return_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        if not confirm_dialog(self, f"Confirmer le retour de « {loc['livre_titre']} » ({loc['etudiant_prenom']} {loc['etudiant_nom']}) ?", title="Confirmation de retour", danger=False):
            return
        try:
            self.loc_ctrl.return_book(loc["id"])
            self.notify("Retour enregistré et stock mis à jour.", "success")
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _delete_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        if not confirm_dialog(self, f"Supprimer l'archive {format_code('LOC', loc['id'])} ?", danger=True):
            return
        try:
            self.loc_ctrl.delete_location(loc["id"])
            self.notify("Archive supprimée.", "success")
            self.refresh()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _export_receipt_pdf(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        path = filedialog.asksaveasfilename(
            parent=self, title="Enregistrer le reçu PDF",
            initialfile=f"recu_{format_code('LOC', loc['id'])}.pdf",
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            self.tools.generate_loan_receipt_pdf(loc["id"], path)
            self.notify("Reçu PDF généré avec succès.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _export_single_overdue_pdf(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        loc = sel["_raw"]
        path = filedialog.asksaveasfilename(
            parent=self, title="Enregistrer l'avis de relance PDF",
            initialfile=f"relance_{format_code('LOC', loc['id'])}.pdf",
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            self.tools.generate_overdue_notice_pdf(path, location_id=loc["id"])
            self.notify("Avis de relance généré.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _export_all_overdue_pdf(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self, title="Exporter toutes les relances de retard",
            initialfile=f"relances_retards_{stamp}.pdf",
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            self.tools.generate_overdue_notice_pdf(path)
            self.notify("Toutes les lettres de relance PDF ont été générées.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _export_excel(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self, title="Exporter les locations",
            initialfile=f"locations_{stamp}.xlsx",
            defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv"), ("JSON", "*.json")],
        )
        if not path:
            return
        try:
            cnt = self.tools.export_dataset("locations", path)
            self.notify(f"Historique exporté ({cnt} lignes).", "success")
        except Exception as exc:
            self.notify(str(exc), "error")
