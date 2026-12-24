"""Vue AAA de gestion des étudiants avec recherche live, historique et export."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledCombobox, LabeledEntry, LabeledPasswordEntry, SearchBar
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from controllers.location_controller import LocationController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseError
from utils.helpers import format_code, format_date_fr, statut_location_label, statut_user_label
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class EtudiantsView(tk.Frame):
    """Gestion complète des étudiants, historique individuel et export Excel."""

    def __init__(
        self,
        parent: tk.Misc,
        utilisateur_controller: UtilisateurController,
        location_controller: LocationController,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.user_ctrl = utilisateur_controller
        self.loc_ctrl = location_controller
        self.tools = tools_controller
        self.notify = notify
        self._build_ui()
        self.refresh()

    def focus_search(self) -> None:
        self.search_bar.focus_input()

    def _build_ui(self) -> None:
        card = tk.Frame(self, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=16)
        card.pack(fill="both", expand=True, padx=24, pady=18)

        toolbar = tk.Frame(card, bg=COLORS["white"])
        toolbar.pack(fill="x", pady=(0, 12))

        self.search_bar = SearchBar(toolbar, "Rechercher un étudiant (nom, prénom, matricule, email)...", on_search=lambda _q: self.refresh())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.statut_var = tk.StringVar(value="Tous les statuts")
        st_cb = ttk.Combobox(toolbar, textvariable=self.statut_var, values=["Tous les statuts", "Actifs", "Inactifs"], state="readonly", width=16)
        st_cb.pack(side="left", padx=(0, 8))
        st_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png", padx=10).pack(side="left", padx=(0, 6))
        make_button(toolbar, "Excel", self._export_excel, variant="sage", icon_name="download_white.png", padx=10).pack(side="left", padx=(0, 8))
        make_button(toolbar, "Ajouter", lambda: self._open_form(None), variant="info", icon_name="plus_white.png", padx=13).pack(side="right")

        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_var = tk.StringVar(value="Sélectionnez un étudiant dans le tableau.")
        tk.Label(action_bar, textvariable=self.sel_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        btn_box = tk.Frame(action_bar, bg=COLORS["white"])
        btn_box.pack(side="right")
        self.btn_history = make_button(btn_box, "Historique emprunts", self._open_history_dialog, variant="sage", pady=4, state="disabled")
        self.btn_history.pack(side="left", padx=(0, 6))
        self.btn_edit = make_button(btn_box, "Modifier", self._edit_selected, variant="info", icon_name="edit_white.png", pady=4, state="disabled")
        self.btn_edit.pack(side="left", padx=(0, 6))
        self.btn_delete = make_button(btn_box, "Supprimer", self._delete_selected, variant="danger", icon_name="trash_white.png", pady=4, state="disabled")
        self.btn_delete.pack(side="left")

        columns = [
            {"key": "matricule", "label": "Matricule", "width": 95, "anchor": "center"},
            {"key": "nom", "label": "Nom", "width": 135, "anchor": "w"},
            {"key": "prenom", "label": "Prénom", "width": 135, "anchor": "w"},
            {"key": "email", "label": "Email", "width": 205, "anchor": "w"},
            {"key": "telephone", "label": "Téléphone", "width": 130, "anchor": "w"},
            {"key": "date_inscription", "label": "Inscription", "width": 100, "anchor": "center"},
            {"key": "actifs", "label": "En cours", "width": 80, "anchor": "center", "stretch": False},
            {"key": "statut", "label": "Statut", "width": 85, "anchor": "center"},
        ]

        self.table = DataTable(
            card,
            columns=columns,
            on_select=self._on_select,
            on_double_click=lambda _r: self._edit_selected(),
            context_menu_builder=lambda _r: [
                ("Historique des emprunts", self._open_history_dialog),
                None,
                ("Modifier", self._edit_selected),
                ("Supprimer", self._delete_selected),
            ],
            empty_message="Aucun étudiant trouvé.",
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        st_lbl = self.statut_var.get()
        statut = "actif" if st_lbl == "Actifs" else ("inactif" if st_lbl == "Inactifs" else None)
        try:
            students = self.user_ctrl.list_students(search=self.search_bar.get(), statut=statut)
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return
        rows = [
            {
                "matricule": s.get("matricule") or "—",
                "nom": s["nom"],
                "prenom": s["prenom"],
                "email": s["email"],
                "telephone": s.get("telephone") or "—",
                "date_inscription": format_date_fr(s.get("date_creation")),
                "actifs": int(s.get("emprunts_actifs") or 0),
                "statut": statut_user_label(s["statut"]),
                "_tag": "badge_ok" if s["statut"] == "actif" else "badge_muted",
                "_raw": s,
            }
            for s in students
        ]
        self.table.set_data(rows)

    def _on_select(self, row: Optional[dict]) -> None:
        state = "normal" if row else "disabled"
        for b in (self.btn_history, self.btn_edit, self.btn_delete):
            b.configure(state=state)
        if row:
            s = row["_raw"]
            self.sel_var.set(f"{s.get('matricule')} — {s['prenom']} {s['nom']} ({s.get('total_emprunts', 0)} emprunt(s) au total)")
        else:
            self.sel_var.set("Sélectionnez un étudiant dans le tableau.")

    def _export_excel(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self, title="Exporter les étudiants",
            initialfile=f"etudiants_{stamp}.xlsx",
            defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv"), ("JSON", "*.json")],
        )
        if not path:
            return
        try:
            cnt = self.tools.export_dataset("etudiants", path)
            self.notify(f"Liste exportée ({cnt} étudiants).", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _edit_selected(self) -> None:
        sel = self.table.get_selected()
        if sel:
            self._open_form(sel["_raw"])

    def _open_form(self, student: Optional[dict]) -> None:
        is_edit = student is not None
        dlg = ModalDialog(self, "Modifier l'étudiant" if is_edit else "Ajouter un étudiant", width=560, height=520)
        grid = tk.Frame(dlg.body, bg=COLORS["white"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")

        nom_f = LabeledEntry(grid, "Nom", required=True, initial=student["nom"] if student else "")
        nom_f.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=6)
        prenom_f = LabeledEntry(grid, "Prénom", required=True, initial=student["prenom"] if student else "")
        prenom_f.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=6)
        mat_f = LabeledEntry(grid, "Matricule", required=True, initial=(student.get("matricule") or "") if student else "")
        mat_f.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=6)
        tel_f = LabeledEntry(grid, "Téléphone", initial=(student.get("telephone") or "") if student else "")
        tel_f.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=6)
        email_f = LabeledEntry(grid, "Adresse email", required=True, initial=student["email"] if student else "")
        email_f.grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)
        statut_f = LabeledCombobox(grid, "Statut", options=[("Actif", "actif"), ("Inactif", "inactif")], required=True, selected_value=student["statut"] if student else "actif")
        statut_f.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=6)
        pwd_f = LabeledPasswordEntry(grid, "Mot de passe", required=not is_edit, placeholder_hint="laisser vide pour conserver" if is_edit else "6 car. min.")
        pwd_f.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=6)

        def submit() -> None:
            dlg.clear_error()
            try:
                if is_edit:
                    self.user_ctrl.update_student(
                        student_id=student["id"], nom=nom_f.get(), prenom=prenom_f.get(), matricule=mat_f.get(),  # type: ignore[index]
                        email=email_f.get(), telephone=tel_f.get(), statut=str(statut_f.get_value() or "actif"), password=pwd_f.get() or None,
                    )
                    self.notify("Informations de l'étudiant mises à jour.", "success")
                else:
                    self.user_ctrl.create_student(
                        nom=nom_f.get(), prenom=prenom_f.get(), matricule=mat_f.get(),
                        email=email_f.get(), telephone=tel_f.get(), password=pwd_f.get(), statut=str(statut_f.get_value() or "actif"),
                    )
                    self.notify("Étudiant ajouté avec succès.", "success")
                dlg.destroy()
                self.refresh()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Mettre à jour" if is_edit else "Enregistrer", on_submit=submit)

    def _delete_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        s = sel["_raw"]
        if not confirm_dialog(self, f"Supprimer l'étudiant {s['prenom']} {s['nom']} ({s.get('matricule')}) ?", danger=True):
            return
        try:
            self.user_ctrl.delete_student(s["id"])
            self.notify("Étudiant supprimé avec succès.", "success")
            self.refresh()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _open_history_dialog(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        s = sel["_raw"]
        try:
            loans = self.loc_ctrl.list_locations(utilisateur_id=s["id"])
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return
        dlg = ModalDialog(self, f"Historique — {s['prenom']} {s['nom']} ({s.get('matricule')})", width=780, height=460)
        ht = DataTable(
            dlg.body,
            columns=[
                {"key": "code", "label": "ID", "width": 80, "anchor": "center", "stretch": False},
                {"key": "livre", "label": "Livre", "width": 250, "anchor": "w"},
                {"key": "emprunt", "label": "Emprunt", "width": 100, "anchor": "center"},
                {"key": "prevue", "label": "Échéance", "width": 100, "anchor": "center"},
                {"key": "effective", "label": "Retourné le", "width": 100, "anchor": "center"},
                {"key": "statut", "label": "Statut", "width": 95, "anchor": "center"},
            ],
            page_size=8, empty_message="Aucun emprunt enregistré pour cet étudiant.",
        )
        ht.pack(fill="both", expand=True)
        ht.set_data([
            {
                "code": format_code("LOC", loc["id"]),
                "livre": loc["livre_titre"],
                "emprunt": format_date_fr(loc["date_emprunt"]),
                "prevue": format_date_fr(loc["date_retour_prevue"]),
                "effective": format_date_fr(loc["date_retour_effective"]),
                "statut": statut_location_label(loc["statut"]),
                "_tag": "badge_danger" if loc["statut"] == "en_retard" else ("badge_ok" if loc["statut"] == "en_cours" else "badge_muted"),
                "_raw": loc,
            }
            for loc in loans
        ])
        dlg.add_footer_buttons(cancel_text="Fermer", show_submit=False)
