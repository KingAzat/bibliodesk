"""Vue AAA de gestion des administrateurs."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledCombobox, LabeledEntry, LabeledPasswordEntry, SearchBar
from config import COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseError
from utils.helpers import format_date_fr, role_label, statut_user_label
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class AdministrateursView(tk.Frame):
    """Gestion sécurisée des comptes administrateurs."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        utilisateur_controller: UtilisateurController,
        notify: Callable[[str, str], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.user_ctrl = utilisateur_controller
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

        self.search_bar = SearchBar(toolbar, "Rechercher un administrateur (nom, identifiant, email)...", on_search=lambda _q: self.refresh())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png", padx=10).pack(side="left", padx=(0, 8))
        make_button(toolbar, "Ajouter", lambda: self._open_form(None), variant="info", icon_name="plus_white.png", padx=13).pack(side="right")

        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_var = tk.StringVar(value="Sélectionnez un administrateur.")
        tk.Label(action_bar, textvariable=self.sel_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        btn_box = tk.Frame(action_bar, bg=COLORS["white"])
        btn_box.pack(side="right")
        self.btn_toggle = make_button(btn_box, "Activer / Désactiver", self._toggle_selected, variant="gold", pady=4, state="disabled")
        self.btn_toggle.pack(side="left", padx=(0, 6))
        self.btn_edit = make_button(btn_box, "Modifier", self._edit_selected, variant="info", icon_name="edit_white.png", pady=4, state="disabled")
        self.btn_edit.pack(side="left", padx=(0, 6))
        self.btn_delete = make_button(btn_box, "Supprimer", self._delete_selected, variant="danger", icon_name="trash_white.png", pady=4, state="disabled")
        self.btn_delete.pack(side="left")

        self.table = DataTable(
            card,
            columns=[
                {"key": "nom", "label": "Nom", "width": 150, "anchor": "w"},
                {"key": "prenom", "label": "Prénom", "width": 150, "anchor": "w"},
                {"key": "identifiant", "label": "Identifiant", "width": 130, "anchor": "w"},
                {"key": "email", "label": "Email", "width": 230, "anchor": "w"},
                {"key": "role", "label": "Rôle", "width": 130, "anchor": "center"},
                {"key": "statut", "label": "Statut", "width": 95, "anchor": "center"},
                {"key": "date_creation", "label": "Créé le", "width": 110, "anchor": "center"},
            ],
            on_select=self._on_select,
            on_double_click=lambda _r: self._edit_selected(),
            context_menu_builder=lambda _r: [
                ("Activer / Désactiver", self._toggle_selected),
                ("Modifier", self._edit_selected),
                ("Supprimer", self._delete_selected),
            ],
            empty_message="Aucun administrateur trouvé.",
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        try:
            admins = self.user_ctrl.list_admins(search=self.search_bar.get())
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return
        self.table.set_data([
            {
                "nom": a["nom"],
                "prenom": a["prenom"],
                "identifiant": a.get("identifiant") or "—",
                "email": a["email"],
                "role": role_label(a["role"]),
                "statut": statut_user_label(a["statut"]),
                "date_creation": format_date_fr(a.get("date_creation")),
                "_tag": "badge_ok" if a["statut"] == "actif" else "badge_muted",
                "_raw": a,
            }
            for a in admins
        ])

    def _on_select(self, row: Optional[dict]) -> None:
        state = "normal" if row else "disabled"
        for b in (self.btn_toggle, self.btn_edit, self.btn_delete):
            b.configure(state=state)
        if row:
            a = row["_raw"]
            self.btn_toggle.configure(text="Désactiver" if a["statut"] == "actif" else "Activer")
            self.sel_var.set(f"{a['prenom']} {a['nom']} ({role_label(a['role'])})")
        else:
            self.btn_toggle.configure(text="Activer / Désactiver")
            self.sel_var.set("Sélectionnez un administrateur.")

    def _edit_selected(self) -> None:
        sel = self.table.get_selected()
        if sel:
            self._open_form(sel["_raw"])

    def _open_form(self, admin: Optional[dict]) -> None:
        is_edit = admin is not None
        dlg = ModalDialog(self, "Modifier l'administrateur" if is_edit else "Ajouter un administrateur", width=560, height=540)
        grid = tk.Frame(dlg.body, bg=COLORS["white"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")

        nom_f = LabeledEntry(grid, "Nom", required=True, initial=admin["nom"] if admin else "")
        nom_f.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=6)
        prenom_f = LabeledEntry(grid, "Prénom", required=True, initial=admin["prenom"] if admin else "")
        prenom_f.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=6)
        ident_f = LabeledEntry(grid, "Identifiant", required=True, initial=(admin.get("identifiant") or "") if admin else "")
        ident_f.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=6)
        tel_f = LabeledEntry(grid, "Téléphone", initial=(admin.get("telephone") or "") if admin else "")
        tel_f.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=6)
        email_f = LabeledEntry(grid, "Adresse email", required=True, initial=admin["email"] if admin else "")
        email_f.grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)

        is_super = self.auth.current_user and self.auth.current_user.get("role") == "super_admin"
        role_opts = [("Administrateur", "admin")]
        if is_super or (admin and admin["role"] == "super_admin"):
            role_opts.append(("Super Admin", "super_admin"))
        role_f = LabeledCombobox(grid, "Rôle", options=role_opts, required=True, selected_value=admin["role"] if admin else "admin")
        role_f.grid(row=3, column=0, sticky="ew", padx=(0, 8), pady=6)
        statut_f = LabeledCombobox(grid, "Statut", options=[("Actif", "actif"), ("Inactif", "inactif")], required=True, selected_value=admin["statut"] if admin else "actif")
        statut_f.grid(row=3, column=1, sticky="ew", padx=(8, 0), pady=6)
        pwd_f = LabeledPasswordEntry(grid, "Mot de passe", required=not is_edit, placeholder_hint="laisser vide pour conserver" if is_edit else "6 car. min.")
        pwd_f.grid(row=4, column=0, columnspan=2, sticky="ew", pady=6)

        def submit() -> None:
            dlg.clear_error()
            try:
                if is_edit:
                    self.user_ctrl.update_admin(
                        admin_id=admin["id"], nom=nom_f.get(), prenom=prenom_f.get(), identifiant=ident_f.get(),  # type: ignore[index]
                        email=email_f.get(), role=str(role_f.get_value() or "admin"), statut=str(statut_f.get_value() or "actif"),
                        telephone=tel_f.get(), password=pwd_f.get() or None,
                    )
                    self.notify("Administrateur mis à jour.", "success")
                else:
                    self.user_ctrl.create_admin(
                        nom=nom_f.get(), prenom=prenom_f.get(), identifiant=ident_f.get(),
                        email=email_f.get(), password=pwd_f.get(), role=str(role_f.get_value() or "admin"),
                        telephone=tel_f.get(), statut=str(statut_f.get_value() or "actif"),
                    )
                    self.notify("Administrateur ajouté avec succès.", "success")
                dlg.destroy()
                self.refresh()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Mettre à jour" if is_edit else "Créer", on_submit=submit)

    def _toggle_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        a = sel["_raw"]
        action_lbl = "désactiver" if a["statut"] == "actif" else "activer"
        if not confirm_dialog(self, f"Voulez-vous {action_lbl} le compte de {a['prenom']} {a['nom']} ?", danger=(a["statut"] == "actif")):
            return
        try:
            updated = self.user_ctrl.toggle_admin_status(a["id"])
            self.notify(f"Compte désormais {statut_user_label(updated['statut']).lower()}.", "success")
            self.refresh()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _delete_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        a = sel["_raw"]
        if not confirm_dialog(self, f"Supprimer l'administrateur {a['prenom']} {a['nom']} ?", danger=True):
            return
        try:
            self.user_ctrl.delete_admin(a["id"])
            self.notify("Administrateur supprimé.", "success")
            self.refresh()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
