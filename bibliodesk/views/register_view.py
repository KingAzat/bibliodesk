"""Écran d'inscription étudiant BiblioDesk."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from components.forms import LabeledEntry, LabeledPasswordEntry
from components.icons import IconManager
from config import APP_SUBTITLE, COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from database.connection import DatabaseError
from utils.validators import ValidationError


class RegisterView(tk.Frame):
    """Écran de création de compte étudiant."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        on_register_success: Callable[[str], None],
        on_go_login: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.on_register_success = on_register_success
        self.on_go_login = on_go_login
        self._build_ui()

    def _build_ui(self) -> None:
        wrapper = tk.Frame(self, bg=COLORS["bg"])
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            wrapper,
            bg=COLORS["white"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            width=940,
            height=600,
        )
        card.pack()
        card.pack_propagate(False)

        # Panneau gauche
        left = tk.Frame(card, bg=COLORS["navy"], width=320, padx=32, pady=40)
        left.pack(side="left", fill="both")
        left.pack_propagate(False)

        logo = IconManager.get_logo(width=110)
        if logo is not None:
            logo_lbl = tk.Label(left, image=logo, bg=COLORS["navy"])
            logo_lbl.image = logo  # type: ignore[attr-defined]
            logo_lbl.pack(pady=(20, 14))

        tk.Label(
            left,
            text="BiblioDesk",
            bg=COLORS["navy"],
            fg=COLORS["white"],
            font=(FONT_FAMILY, 22, "bold"),
        ).pack()

        tk.Label(
            left,
            text=APP_SUBTITLE,
            bg=COLORS["navy"],
            fg=COLORS["gold"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(pady=(4, 24))

        tk.Frame(left, bg="#2C4D6E", height=1).pack(fill="x", pady=(0, 20))

        tk.Label(
            left,
            text="Espace Étudiant",
            bg=COLORS["navy"],
            fg=COLORS["white"],
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        info_text = (
            "Créez votre compte personnel pour :\n"
            "• Consulter le catalogue complet\n"
            "• Vérifier la disponibilité des ouvrages\n"
            "• Suivre vos emprunts et échéances\n"
            "• Consulter votre historique"
        )
        tk.Label(
            left,
            text=info_text,
            bg=COLORS["navy"],
            fg="#CBD5E1",
            font=(FONT_FAMILY, 9),
            justify="left",
            anchor="w",
        ).pack(fill="x")

        # Panneau droit : formulaire
        right = tk.Frame(card, bg=COLORS["white"], padx=38, pady=28)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(
            right,
            text="Inscription Étudiant",
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 18, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        tk.Label(
            right,
            text="Tous les champs marqués * sont obligatoires.",
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 18))

        grid = tk.Frame(right, bg=COLORS["white"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        self.nom_field = LabeledEntry(grid, "Nom", required=True)
        self.nom_field.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.prenom_field = LabeledEntry(grid, "Prénom", required=True)
        self.prenom_field.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=6)

        self.matricule_field = LabeledEntry(grid, "Matricule", required=True)
        self.matricule_field.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.telephone_field = LabeledEntry(grid, "Téléphone", required=True)
        self.telephone_field.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=6)

        self.email_field = LabeledEntry(grid, "Adresse email", required=True)
        self.email_field.grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)

        self.password_field = LabeledPasswordEntry(
            grid, "Mot de passe", required=True, placeholder_hint="6 caractères min."
        )
        self.password_field.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=6)

        self.confirm_field = LabeledPasswordEntry(
            grid, "Confirmer le mot de passe", required=True
        )
        self.confirm_field.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=6)

        self.error_var = tk.StringVar(value="")
        tk.Label(
            right,
            textvariable=self.error_var,
            bg=COLORS["white"],
            fg=COLORS["red"],
            font=(FONT_FAMILY, 9, "bold"),
            wraplength=520,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(10, 10))

        btn_submit = tk.Button(
            right,
            text="Créer mon compte",
            command=self._handle_register,
            bg=COLORS["navy"],
            fg=COLORS["white"],
            activebackground=COLORS["navy_hover"],
            activeforeground=COLORS["white"],
            font=(FONT_FAMILY, 11, "bold"),
            relief="flat",
            bd=0,
            pady=10,
            cursor="hand2",
        )
        btn_submit.pack(fill="x", pady=(4, 14))

        bottom = tk.Frame(right, bg=COLORS["white"])
        bottom.pack()
        tk.Label(
            bottom,
            text="Déjà un compte ? ",
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 10),
        ).pack(side="left")
        back_link = tk.Label(
            bottom,
            text="Se connecter",
            bg=COLORS["white"],
            fg=COLORS["blue_info"],
            font=(FONT_FAMILY, 10, "bold"),
            cursor="hand2",
        )
        back_link.pack(side="left")
        back_link.bind("<Button-1>", lambda _e: self.on_go_login())

    def _handle_register(self) -> None:
        self.error_var.set("")
        try:
            user = self.auth.register_student(
                nom=self.nom_field.get(),
                prenom=self.prenom_field.get(),
                matricule=self.matricule_field.get(),
                email=self.email_field.get(),
                telephone=self.telephone_field.get(),
                password=self.password_field.get(),
                confirm_password=self.confirm_field.get(),
            )
            self.on_register_success(
                f"Compte créé avec succès pour {user['prenom']} {user['nom']}. Vous pouvez maintenant vous connecter."
            )
        except (ValidationError, DatabaseError) as exc:
            self.error_var.set(str(exc))
        except Exception as exc:
            self.error_var.set(f"Erreur inattendue : {exc}")
