"""Vue AAA de gestion des catégories avec recherche live et réaffectation sécurisée."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledCombobox, LabeledEntry, LabeledText, SearchBar
from config import COLORS, FONT_FAMILY
from controllers.categorie_controller import CategorieController
from database.connection import DatabaseError
from services.categorie_service import CategoryHasBooksError
from utils.helpers import format_code, truncate_text
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class CategoriesView(tk.Frame):
    """CRUD et recherche des catégories de livres."""

    def __init__(
        self,
        parent: tk.Misc,
        categorie_controller: CategorieController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.cat_ctrl = categorie_controller
        self.notify = notify
        self._all_categories: list[dict] = []
        self._build_ui()
        self.refresh()

    def focus_search(self) -> None:
        self.search_bar.focus_input()

    def _build_ui(self) -> None:
        card = tk.Frame(self, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=16)
        card.pack(fill="both", expand=True, padx=24, pady=18)

        toolbar = tk.Frame(card, bg=COLORS["white"])
        toolbar.pack(fill="x", pady=(0, 12))

        self.search_bar = SearchBar(toolbar, "Rechercher une catégorie...", on_search=lambda _q: self.refresh())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png", padx=10).pack(side="left", padx=(0, 8))
        make_button(toolbar, "Ajouter", lambda: self._open_form(None), variant="info", icon_name="plus_white.png", padx=13).pack(side="right")

        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_var = tk.StringVar(value="Sélectionnez une catégorie.")
        tk.Label(action_bar, textvariable=self.sel_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        btn_box = tk.Frame(action_bar, bg=COLORS["white"])
        btn_box.pack(side="right")
        self.btn_edit = make_button(btn_box, "Modifier", self._edit_selected, variant="info", icon_name="edit_white.png", pady=4, state="disabled")
        self.btn_edit.pack(side="left", padx=(0, 6))
        self.btn_delete = make_button(btn_box, "Supprimer", self._delete_selected, variant="danger", icon_name="trash_white.png", pady=4, state="disabled")
        self.btn_delete.pack(side="left")

        self.table = DataTable(
            card,
            columns=[
                {"key": "code", "label": "ID", "width": 80, "anchor": "center", "stretch": False},
                {"key": "nom", "label": "Nom de la catégorie", "width": 220, "anchor": "w"},
                {"key": "description", "label": "Description", "width": 440, "anchor": "w"},
                {"key": "nb_livres", "label": "Nombre de livres", "width": 140, "anchor": "center"},
            ],
            on_select=self._on_select,
            on_double_click=lambda _r: self._edit_selected(),
            context_menu_builder=lambda _r: [("Modifier", self._edit_selected), ("Supprimer", self._delete_selected)],
            empty_message="Aucune catégorie trouvée.",
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        try:
            cats = self.cat_ctrl.list_categories(search=self.search_bar.get())
            self._all_categories = self.cat_ctrl.list_categories("")
        except DatabaseError as exc:
            self.notify(str(exc), "error")
            return
        self.table.set_data([
            {
                "code": format_code("CAT", c["id"]),
                "nom": c["nom"],
                "description": truncate_text(c.get("description") or "—", 80),
                "nb_livres": c["nb_livres"],
                "_raw": c,
            }
            for c in cats
        ])

    def _on_select(self, row: Optional[dict]) -> None:
        state = "normal" if row else "disabled"
        self.btn_edit.configure(state=state)
        self.btn_delete.configure(state=state)
        self.sel_var.set(f"{row['_raw']['nom']} ({row['_raw']['nb_livres']} livre(s))" if row else "Sélectionnez une catégorie.")

    def _edit_selected(self) -> None:
        sel = self.table.get_selected()
        if sel:
            self._open_form(sel["_raw"])

    def _open_form(self, cat: Optional[dict]) -> None:
        is_edit = cat is not None
        dlg = ModalDialog(self, "Modifier la catégorie" if is_edit else "Nouvelle catégorie", width=480, height=360)
        nom_f = LabeledEntry(dlg.body, "Nom de la catégorie", required=True, initial=cat["nom"] if cat else "")
        nom_f.pack(fill="x", pady=(0, 12))
        desc_f = LabeledText(dlg.body, "Description", height=4, initial=(cat.get("description") or "") if cat else "")
        desc_f.pack(fill="both", expand=True)

        def submit() -> None:
            dlg.clear_error()
            try:
                if is_edit:
                    self.cat_ctrl.update_category(cat["id"], nom_f.get(), desc_f.get())  # type: ignore[index]
                    self.notify("Catégorie mise à jour.", "success")
                else:
                    self.cat_ctrl.create_category(nom_f.get(), desc_f.get())
                    self.notify("Catégorie ajoutée.", "success")
                dlg.destroy()
                self.refresh()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Mettre à jour" if is_edit else "Créer", on_submit=submit)

    def _delete_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        cat = sel["_raw"]
        if not confirm_dialog(self, f"Supprimer la catégorie « {cat['nom']} » ?", danger=True):
            return
        try:
            self.cat_ctrl.delete_category(cat["id"])
            self.notify("Catégorie supprimée.", "success")
            self.refresh()
        except CategoryHasBooksError as exc:
            others = [c for c in self._all_categories if c["id"] != cat["id"]]
            if not others:
                self.notify(str(exc), "error")
                return
            dlg = ModalDialog(self, "Réaffectation requise avant suppression", width=490, height=300)
            tk.Label(dlg.body, text=str(exc), bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 9), wraplength=430, justify="left").pack(fill="x", pady=(0, 14))
            target_cb = LabeledCombobox(dlg.body, "Réaffecter les livres vers", options=[(o["nom"], o["id"]) for o in others], required=True)
            target_cb.pack(fill="x")

            def submit_reassign() -> None:
                tid = target_cb.get_value()
                if tid is None:
                    dlg.set_error("Sélectionnez une catégorie cible.")
                    return
                try:
                    self.cat_ctrl.delete_category(cat["id"], reassign_to_category_id=int(tid))  # type: ignore[arg-type]
                    dlg.destroy()
                    self.notify("Livres réaffectés et catégorie supprimée.", "success")
                    self.refresh()
                except (ValidationError, AuthorizationError, DatabaseError) as exc2:
                    dlg.set_error(str(exc2))

            dlg.add_footer_buttons(submit_text="Réaffecter et supprimer", on_submit=submit_reassign)
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
