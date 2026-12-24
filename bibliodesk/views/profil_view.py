"""Vue de gestion du profil utilisateur (écran 6)."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog
from typing import Callable, Optional

from components.forms import LabeledEntry, LabeledPasswordEntry
from components.icons import IconManager
from config import COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from database.connection import DatabaseError
from services.auth_service import AuthenticationError
from utils.helpers import format_date_fr, role_label
from utils.validators import ValidationError


class ProfilView(tk.Frame):
    """Consultation et mise à jour du profil, photo et mot de passe."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        notify: Callable[[str, str], None],
        on_profile_updated: Callable[[dict], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.notify = notify
        self.on_profile_updated = on_profile_updated
        self._selected_photo_path: Optional[str] = None
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        card = tk.Frame(
            self,
            bg=COLORS["white"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            padx=32,
            pady=28,
        )
        card.pack(fill="both", expand=True, padx=24, pady=20)

        layout = tk.Frame(card, bg=COLORS["white"])
        layout.pack(fill="both", expand=True)

        # Colonne gauche : Photo & Résumé
        left = tk.Frame(layout, bg=COLORS["white"], width=270, padx=16)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        self._avatar_lbl = tk.Label(left, bg=COLORS["white"])
        self._avatar_lbl.pack(pady=(16, 14))

        tk.Button(
            left,
            text="Changer photo",
            command=self._choose_photo,
            bg="#EEF1F4",
            fg=COLORS["navy"],
            activebackground="#E2E6EA",
            font=(FONT_FAMILY, 9, "bold"),
            relief="flat",
            padx=16,
            pady=7,
            cursor="hand2",
        ).pack(pady=(0, 18))

        tk.Frame(left, bg=COLORS["border"], height=1).pack(fill="x", pady=(4, 16))

        self.summary_name = tk.StringVar()
        self.summary_role = tk.StringVar()
        self.summary_id = tk.StringVar()
        self.summary_since = tk.StringVar()

        tk.Label(
            left,
            textvariable=self.summary_name,
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 12, "bold"),
            wraplength=230,
        ).pack(pady=(0, 4))

        tk.Label(
            left,
            textvariable=self.summary_role,
            bg=COLORS["sage_light"],
            fg=COLORS["sage"],
            font=(FONT_FAMILY, 9, "bold"),
            padx=12,
            pady=3,
        ).pack(pady=(2, 12))

        tk.Label(
            left,
            textvariable=self.summary_id,
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
        ).pack(pady=2)

        tk.Label(
            left,
            textvariable=self.summary_since,
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
        ).pack(pady=2)

        # Séparateur vertical
        tk.Frame(layout, bg=COLORS["border"], width=1).pack(side="left", fill="y", padx=18)

        # Colonne droite : Informations & Mot de passe
        right = tk.Frame(layout, bg=COLORS["white"], padx=16)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(
            right,
            text="Informations personnelles",
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 13, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(4, 12))

        info_grid = tk.Frame(right, bg=COLORS["white"])
        info_grid.pack(fill="x")
        info_grid.columnconfigure(0, weight=1, uniform="p")
        info_grid.columnconfigure(1, weight=1, uniform="p")

        self.nom_f = LabeledEntry(info_grid, "Nom", required=True)
        self.nom_f.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.prenom_f = LabeledEntry(info_grid, "Prénom", required=True)
        self.prenom_f.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=6)

        self.email_f = LabeledEntry(info_grid, "Adresse email", required=True)
        self.email_f.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.tel_f = LabeledEntry(info_grid, "Téléphone")
        self.tel_f.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=6)

        btn_save_info = tk.Button(
            right,
            text="Enregistrer les modifications",
            command=self._save_profile,
            bg=COLORS["navy"],
            fg=COLORS["white"],
            activebackground=COLORS["navy_hover"],
            activeforeground=COLORS["white"],
            font=(FONT_FAMILY, 10, "bold"),
            relief="flat",
            padx=18,
            pady=8,
            cursor="hand2",
        )
        btn_save_info.pack(anchor="e", pady=(12, 18))

        tk.Frame(right, bg=COLORS["border"], height=1).pack(fill="x", pady=(0, 18))

        # Section Mot de passe
        tk.Label(
            right,
            text="Modifier le mot de passe",
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 13, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 12))

        pwd_grid = tk.Frame(right, bg=COLORS["white"])
        pwd_grid.pack(fill="x")
        pwd_grid.columnconfigure(0, weight=1, uniform="pw")
        pwd_grid.columnconfigure(1, weight=1, uniform="pw")

        self.old_pwd_f = LabeledPasswordEntry(pwd_grid, "Ancien mot de passe", required=True)
        self.old_pwd_f.grid(row=0, column=0, columnspan=2, sticky="ew", pady=6)

        self.new_pwd_f = LabeledPasswordEntry(
            pwd_grid, "Nouveau mot de passe", required=True, placeholder_hint="6 car. min."
        )
        self.new_pwd_f.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.confirm_pwd_f = LabeledPasswordEntry(
            pwd_grid, "Confirmer le nouveau mot de passe", required=True
        )
        self.confirm_pwd_f.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=6)

        btn_pwd = tk.Button(
            right,
            text="Mettre à jour le mot de passe",
            command=self._change_password,
            bg=COLORS["blue_info"],
            fg=COLORS["white"],
            activebackground=COLORS["navy"],
            activeforeground=COLORS["white"],
            font=(FONT_FAMILY, 10, "bold"),
            relief="flat",
            padx=18,
            pady=8,
            cursor="hand2",
        )
        btn_pwd.pack(anchor="e", pady=(14, 0))

    def refresh(self) -> None:
        user = self.auth.refresh_profile() or self.auth.current_user
        if not user:
            return
        self._selected_photo_path = None
        self.nom_f.set(user.get("nom", ""))
        self.prenom_f.set(user.get("prenom", ""))
        self.email_f.set(user.get("email", ""))
        self.tel_f.set(user.get("telephone") or "")

        self.summary_name.set(f"{user.get('prenom', '')} {user.get('nom', '')}")
        self.summary_role.set(role_label(user.get("role", "")))
        code = user.get("matricule") or user.get("identifiant") or "—"
        self.summary_id.set(f"Identifiant : {code}")
        self.summary_since.set(f"Membre depuis : {format_date_fr(user.get('date_creation'))}")

        avatar = IconManager.load_avatar(user.get("photo"), size=112)
        self._avatar_lbl.configure(image=avatar)
        self._avatar_lbl.image = avatar  # type: ignore[attr-defined]

    def _choose_photo(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Choisir une photo de profil",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")],
        )
        if not path:
            return
        self._selected_photo_path = path
        preview = IconManager.load_avatar(path, size=112)
        self._avatar_lbl.configure(image=preview)
        self._avatar_lbl.image = preview  # type: ignore[attr-defined]
        self.notify("Aperçu chargé. Cliquez sur « Enregistrer les modifications » pour valider.", "info")

    def _save_profile(self) -> None:
        try:
            updated = self.auth.update_profile(
                nom=self.nom_f.get(),
                prenom=self.prenom_f.get(),
                email=self.email_f.get(),
                telephone=self.tel_f.get(),
                photo_source_path=self._selected_photo_path,
            )
            self._selected_photo_path = None
            self.refresh()
            self.on_profile_updated(updated)
            self.notify("Profil mis à jour avec succès.", "success")
        except (ValidationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _change_password(self) -> None:
        try:
            self.auth.change_password(
                old_password=self.old_pwd_f.get(),
                new_password=self.new_pwd_f.get(),
                confirm_password=self.confirm_pwd_f.get(),
            )
            self.old_pwd_f.set("")
            self.new_pwd_f.set("")
            self.confirm_pwd_f.set("")
            self.notify("Mot de passe modifié avec succès.", "success")
        except (ValidationError, AuthenticationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
