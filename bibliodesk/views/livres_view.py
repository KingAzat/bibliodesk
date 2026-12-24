"""Vue AAA de gestion et consultation du catalogue (recherche live, import/export, emprunt/réservation)."""

from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, ttk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledCombobox, LabeledEntry, LabeledText, SearchBar, SearchableSelector
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from controllers.auth_controller import AuthController
from controllers.categorie_controller import CategorieController
from controllers.livre_controller import LivreController
from controllers.location_controller import LocationController
from controllers.reservation_controller import ReservationController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseError
from utils.helpers import format_code, truncate_text
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class LivresView(tk.Frame):
    """Catalogue complet avec actions rapides, export Excel, réservation étudiante et emprunt admin."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        livre_controller: LivreController,
        categorie_controller: CategorieController,
        location_controller: LocationController,
        reservation_controller: ReservationController,
        utilisateur_controller: UtilisateurController,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
        on_navigate: Callable[[str], None],
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.livre_ctrl = livre_controller
        self.cat_ctrl = categorie_controller
        self.loc_ctrl = location_controller
        self.res_ctrl = reservation_controller
        self.user_ctrl = utilisateur_controller
        self.tools = tools_controller
        self.notify = notify
        self.on_navigate = on_navigate
        self.on_data_changed = on_data_changed
        self._categories: list[dict] = []
        self._cat_label_to_id: dict[str, Optional[int]] = {"Toutes les catégories": None}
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

        self.search_bar = SearchBar(toolbar, "Rechercher un livre, auteur, ISBN, éditeur...", on_search=lambda _q: self.load_books())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.cat_filter_var = tk.StringVar(value="Toutes les catégories")
        self.cat_combo = ttk.Combobox(toolbar, textvariable=self.cat_filter_var, state="readonly", width=19)
        self.cat_combo.pack(side="left", padx=(0, 8))
        self.cat_combo.bind("<<ComboboxSelected>>", lambda _e: self.load_books())

        self.avail_var = tk.StringVar(value="Toutes disponibilités")
        avail_cb = ttk.Combobox(
            toolbar,
            textvariable=self.avail_var,
            values=["Toutes disponibilités", "Disponibles uniquement", "Indisponibles"],
            state="readonly",
            width=19,
        )
        avail_cb.pack(side="left", padx=(0, 8))
        avail_cb.bind("<<ComboboxSelected>>", lambda _e: self.load_books())

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png", padx=10).pack(side="left", padx=(0, 6))

        if is_admin:
            make_button(toolbar, "Importer", lambda: self.on_navigate("import_export"), variant="outline", icon_name="download_navy.png", padx=10).pack(side="left", padx=(0, 6))
            make_button(toolbar, "Excel", self._export_excel, variant="sage", icon_name="download_white.png", padx=10).pack(side="left", padx=(0, 8))
            make_button(toolbar, "Ajouter", self._open_add_dialog, variant="info", icon_name="plus_white.png", padx=13).pack(side="right")

        # Barre d'actions contextuelles
        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_info_var = tk.StringVar(value="Sélectionnez un livre (double-clic ou clic droit pour les actions).")
        tk.Label(action_bar, textvariable=self.sel_info_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        btn_box = tk.Frame(action_bar, bg=COLORS["white"])
        btn_box.pack(side="right")

        self.btn_details = make_button(btn_box, "Détails", self._open_details_dialog, variant="ghost", pady=4, state="disabled")
        self.btn_details.pack(side="left", padx=(0, 6))

        self.btn_reserve: Optional[tk.Button] = None
        self.btn_borrow: Optional[tk.Button] = None
        self.btn_edit: Optional[tk.Button] = None
        self.btn_delete: Optional[tk.Button] = None

        if is_admin:
            self.btn_borrow = make_button(btn_box, "Emprunter", self._quick_borrow_selected, variant="sage", icon_name="check_white.png", pady=4, state="disabled")
            self.btn_borrow.pack(side="left", padx=(0, 6))
            self.btn_edit = make_button(btn_box, "Modifier", self._open_edit_dialog, variant="info", icon_name="edit_white.png", pady=4, state="disabled")
            self.btn_edit.pack(side="left", padx=(0, 6))
            self.btn_delete = make_button(btn_box, "Supprimer", self._delete_selected, variant="danger", icon_name="trash_white.png", pady=4, state="disabled")
            self.btn_delete.pack(side="left")
        else:
            self.btn_reserve = make_button(btn_box, "Réserver ce livre", self._reserve_selected, variant="primary", pady=4, state="disabled")
            self.btn_reserve.pack(side="left")

        columns = [
            {"key": "code", "label": "ID", "width": 68, "anchor": "center", "stretch": False},
            {"key": "isbn", "label": "ISBN", "width": 125, "anchor": "w"},
            {"key": "titre", "label": "Titre", "width": 235, "anchor": "w"},
            {"key": "auteur", "label": "Auteur", "width": 170, "anchor": "w"},
            {"key": "categorie", "label": "Catégorie", "width": 125, "anchor": "w"},
            {"key": "annee", "label": "Année", "width": 70, "anchor": "center", "stretch": False},
            {"key": "totale", "label": "Total", "width": 65, "anchor": "center", "stretch": False},
            {"key": "disponible", "label": "Dispo.", "width": 75, "anchor": "center", "stretch": False},
            {"key": "statut_dispo", "label": "Statut", "width": 105, "anchor": "center"},
        ]

        self.table = DataTable(
            card,
            columns=columns,
            on_select=self._on_row_select,
            on_double_click=lambda _r: self._open_edit_dialog() if self.auth.is_admin() else self._open_details_dialog(),
            context_menu_builder=self._build_context_menu,
            empty_message="Aucun livre ne correspond à vos critères.",
        )
        self.table.pack(fill="both", expand=True)

    def _build_context_menu(self, row: dict):
        book = row["_raw"]
        items: list = [("Voir la fiche détaillée", self._open_details_dialog)]
        if self.auth.is_admin():
            items.append(None)
            if book["quantite_disponible"] > 0:
                items.append(("Emprunter ce livre", self._quick_borrow_selected))
            items.append(("Modifier", self._open_edit_dialog))
            items.append(("Supprimer", self._delete_selected))
        else:
            items.append(None)
            items.append(("Réserver ce livre", self._reserve_selected))
        return items

    def refresh(self) -> None:
        self._load_categories()
        self.load_books()

    def _load_categories(self) -> None:
        try:
            self._categories = self.cat_ctrl.list_categories()
            self._cat_label_to_id = {"Toutes les catégories": None}
            values = ["Toutes les catégories"]
            for cat in self._categories:
                self._cat_label_to_id[cat["nom"]] = cat["id"]
                values.append(cat["nom"])
            self.cat_combo.configure(values=values)
            if self.cat_filter_var.get() not in self._cat_label_to_id:
                self.cat_filter_var.set("Toutes les catégories")
        except DatabaseError as exc:
            self.notify(str(exc), "error")

    def load_books(self) -> None:
        cat_id = self._cat_label_to_id.get(self.cat_filter_var.get())
        avail_label = self.avail_var.get()
        avail = (
            "disponible" if avail_label == "Disponibles uniquement"
            else ("indisponible" if avail_label == "Indisponibles" else None)
        )
        try:
            books = self.livre_ctrl.list_books(search=self.search_bar.get(), categorie_id=cat_id, availability=avail)
        except DatabaseError as exc:
            self.notify(str(exc), "error")
            return

        rows = []
        for b in books:
            dispo = b["quantite_disponible"]
            rows.append(
                {
                    "code": format_code("L", b["id"]),
                    "isbn": b.get("isbn") or "—",
                    "titre": truncate_text(b["titre"], 42),
                    "auteur": truncate_text(b["auteur"], 28),
                    "categorie": b["categorie_nom"],
                    "annee": b.get("annee_publication") or "—",
                    "totale": b["quantite_totale"],
                    "disponible": dispo,
                    "statut_dispo": "Disponible" if dispo > 0 else "Indisponible",
                    "_tag": "badge_ok" if dispo > 0 else "badge_danger",
                    "_raw": b,
                }
            )
        self.table.set_data(rows)

    def _on_row_select(self, row: Optional[dict]) -> None:
        has_sel = row is not None
        self.btn_details.configure(state="normal" if has_sel else "disabled")
        if self.btn_reserve is not None:
            self.btn_reserve.configure(state="normal" if has_sel else "disabled")
        if self.btn_edit is not None:
            self.btn_edit.configure(state="normal" if has_sel else "disabled")
        if self.btn_delete is not None:
            self.btn_delete.configure(state="normal" if has_sel else "disabled")
        if self.btn_borrow is not None:
            can_borrow = has_sel and row["_raw"]["quantite_disponible"] > 0  # type: ignore[index]
            self.btn_borrow.configure(state="normal" if can_borrow else "disabled")
        if has_sel:
            raw = row["_raw"]  # type: ignore[index]
            self.sel_info_var.set(f"{format_code('L', raw['id'])} — {raw['titre']} ({raw['quantite_disponible']}/{raw['quantite_totale']} dispo.)")
        else:
            self.sel_info_var.set("Sélectionnez un livre (double-clic ou clic droit pour les actions).")

    def _open_details_dialog(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        book = sel["_raw"]
        dlg = ModalDialog(self, f"Fiche livre — {format_code('L', book['id'])}", width=550, height=470)
        for lbl, val in [
            ("Titre", book["titre"]),
            ("Auteur", book["auteur"]),
            ("Catégorie", book["categorie_nom"]),
            ("ISBN", book.get("isbn") or "Non renseigné"),
            ("Éditeur", book.get("editeur") or "Non renseigné"),
            ("Année de publication", str(book.get("annee_publication") or "Non renseignée")),
            ("Stock", f"{book['quantite_disponible']} disponible(s) sur {book['quantite_totale']}"),
        ]:
            row = tk.Frame(dlg.body, bg=COLORS["white"])
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"{lbl} :", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9, "bold"), width=20, anchor="w").pack(side="left")
            tk.Label(row, text=val, bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 10), wraplength=310, justify="left", anchor="w").pack(side="left", fill="x", expand=True)

        tk.Label(dlg.body, text="Description :", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(10, 4))
        tk.Label(dlg.body, text=book.get("description") or "Aucune description disponible.", bg=COLORS["surface_alt"], fg=COLORS["text"], font=(FONT_FAMILY, 9), wraplength=480, justify="left", anchor="nw", padx=12, pady=10).pack(fill="both", expand=True)
        dlg.add_footer_buttons(cancel_text="Fermer", show_submit=False)

    def _quick_borrow_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        book = sel["_raw"]
        try:
            students = self.user_ctrl.list_students(statut="actif")
            days = self.loc_ctrl.get_default_loan_days()
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        dlg = ModalDialog(self, f"Emprunt rapide — {truncate_text(book['titre'], 32)}", width=520, height=440)
        tk.Label(dlg.body, text=f"Livre : {book['titre']} ({book['quantite_disponible']} dispo.)", bg=COLORS["navy_tint"], fg=COLORS["navy"], font=(FONT_FAMILY, 9, "bold"), padx=12, pady=8, anchor="w").pack(fill="x", pady=(0, 10))

        student_sel = SearchableSelector(
            dlg.body,
            "Choisir un étudiant (tapez pour filtrer)",
            options=[(f"{s.get('matricule')} — {s['prenom']} {s['nom']}", s["id"]) for s in students],
            required=True,
            list_height=5,
        )
        student_sel.pack(fill="x", pady=(0, 10))

        today = date.today()
        due_f = LabeledEntry(dlg.body, "Date de retour prévue (JJ/MM/AAAA)", required=True, initial=(today + timedelta(days=days)).strftime("%d/%m/%Y"))
        due_f.pack(fill="x")

        def submit() -> None:
            sid = student_sel.get_value()
            if sid is None:
                dlg.set_error("Sélectionnez un étudiant.")
                return
            try:
                self.loc_ctrl.create_location(utilisateur_id=int(sid), livre_id=book["id"], date_emprunt=today, date_retour_prevue=due_f.get())  # type: ignore[arg-type]
                dlg.destroy()
                self.notify("Emprunt enregistré et stock mis à jour.", "success")
                self.load_books()
                if self.on_data_changed:
                    self.on_data_changed()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Valider l'emprunt", on_submit=submit)

    def _reserve_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        book = sel["_raw"]
        if not confirm_dialog(self, f"Souhaitez-vous réserver l'ouvrage « {book['titre']} » ?", title="Réserver ce livre", danger=False):
            return
        try:
            self.res_ctrl.create_reservation(livre_id=book["id"])
            self.notify("Réservation créée ! Retrouvez-la dans « Mes réservations ».", "success")
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _export_excel(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le catalogue",
            initialfile=f"catalogue_livres_{stamp}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv"), ("JSON", "*.json")],
        )
        if not path:
            return
        try:
            cnt = self.tools.export_dataset("livres", path)
            self.notify(f"Catalogue exporté ({cnt} livres).", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    def _open_add_dialog(self) -> None:
        self._open_book_form(None)

    def _open_edit_dialog(self) -> None:
        sel = self.table.get_selected()
        if sel:
            self._open_book_form(sel["_raw"])

    def _open_book_form(self, book: Optional[dict]) -> None:
        self._load_categories()
        if not self._categories:
            self.notify("Créez d'abord au moins une catégorie.", "warning")
            return

        is_edit = book is not None
        dlg = ModalDialog(self, "Modifier un livre" if is_edit else "Ajouter un livre", width=600, height=590)
        grid = tk.Frame(dlg.body, bg=COLORS["white"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")

        titre_f = LabeledEntry(grid, "Titre", required=True, initial=book["titre"] if book else "")
        titre_f.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        auteur_f = LabeledEntry(grid, "Auteur", required=True, initial=book["auteur"] if book else "")
        auteur_f.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=5)
        isbn_f = LabeledEntry(grid, "ISBN", initial=(book.get("isbn") or "") if book else "")
        isbn_f.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=5)
        cat_f = LabeledCombobox(grid, "Catégorie", options=[(c["nom"], c["id"]) for c in self._categories], required=True, selected_value=book["categorie_id"] if book else None)
        cat_f.grid(row=2, column=0, sticky="ew", padx=(0, 8), pady=5)
        editeur_f = LabeledEntry(grid, "Éditeur", initial=(book.get("editeur") or "") if book else "")
        editeur_f.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=5)
        annee_f = LabeledEntry(grid, "Année de publication", initial=str(book["annee_publication"]) if (book and book.get("annee_publication")) else "")
        annee_f.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=5)
        qte_f = LabeledEntry(grid, "Quantité totale", required=True, initial=str(book["quantite_totale"]) if book else "1")
        qte_f.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=5)
        desc_f = LabeledText(dlg.body, "Description", height=4, initial=(book.get("description") or "") if book else "")
        desc_f.pack(fill="both", expand=True, pady=(8, 0))

        def submit() -> None:
            dlg.clear_error()
            cat_id = cat_f.get_value()
            if cat_id is None:
                dlg.set_error("Veuillez sélectionner une catégorie.")
                return
            try:
                if is_edit:
                    self.livre_ctrl.update_book(
                        book_id=book["id"], titre=titre_f.get(), auteur=auteur_f.get(), categorie_id=int(cat_id),  # type: ignore[arg-type,index]
                        quantite_totale=qte_f.get(), isbn=isbn_f.get(), editeur=editeur_f.get(), annee_publication=annee_f.get(), description=desc_f.get(),
                    )
                    self.notify("Livre mis à jour avec succès.", "success")
                else:
                    self.livre_ctrl.create_book(
                        titre=titre_f.get(), auteur=auteur_f.get(), categorie_id=int(cat_id),  # type: ignore[arg-type]
                        quantite_totale=qte_f.get(), isbn=isbn_f.get(), editeur=editeur_f.get(), annee_publication=annee_f.get(), description=desc_f.get(),
                    )
                    self.notify("Livre ajouté au catalogue.", "success")
                dlg.destroy()
                self.load_books()
                if self.on_data_changed:
                    self.on_data_changed()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Mettre à jour" if is_edit else "Ajouter", on_submit=submit)

    def _delete_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        book = sel["_raw"]
        if not confirm_dialog(self, f"Voulez-vous vraiment supprimer le livre « {book['titre']} » ?", danger=True):
            return
        try:
            self.livre_ctrl.delete_book(book["id"])
            self.notify("Livre supprimé avec succès.", "success")
            self.load_books()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
