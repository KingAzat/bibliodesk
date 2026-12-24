"""Écran de connexion éditorial AAA de BiblioDesk."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from components.icons import IconManager
from config import APP_SLOGAN, APP_SUBTITLE, APP_VERSION, COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from database.connection import DatabaseError
from services.auth_service import AuthenticationError
from utils.validators import ValidationError


class LoginView(tk.Frame):
    """Écran de connexion haut de gamme inspiré du storyboard."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        on_login_success: Callable[[dict], None],
        on_go_register: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.on_login_success = on_login_success
        self.on_go_register = on_go_register
        self._show_password = False
        self._build_ui()

    def _build_ui(self) -> None:
        wrapper = tk.Frame(self, bg=COLORS["bg"])
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            wrapper,
            bg=COLORS["white"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            width=920,
            height=520,
        )
        card.pack()
        card.pack_propagate(False)

        # Colonne gauche : héros bleu marine profond + filet doré
        left = tk.Frame(card, bg=COLORS["navy"], width=410, padx=40, pady=40)
        left.pack(side="left", fill="both")
        left.pack_propagate(False)

        tk.Frame(left, bg=COLORS["gold"], height=3, width=64).pack(anchor="w", pady=(8, 22))

        logo = IconManager.get_logo(width=126)
        if logo is not None:
            logo_lbl = tk.Label(left, image=logo, bg=COLORS["navy"])
            logo_lbl.image = logo  # type: ignore[attr-defined]
            logo_lbl.pack(anchor="w", pady=(0, 14))

        brand_row = tk.Frame(left, bg=COLORS["navy"])
        brand_row.pack(anchor="w")
        tk.Label(brand_row, text="Biblio", bg=COLORS["navy"], fg=COLORS["white"], font=(FONT_FAMILY, 28, "bold")).pack(side="left")
        tk.Label(brand_row, text="Desk", bg=COLORS["navy"], fg=COLORS["gold"], font=(FONT_FAMILY, 28, "bold")).pack(side="left")

        tk.Label(left, text=APP_SUBTITLE, bg=COLORS["navy"], fg=COLORS["gold"], font=(FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x", pady=(4, 4))
        tk.Label(left, text=APP_SLOGAN, bg=COLORS["navy"], fg=COLORS["sidebar_text"], font=(FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(0, 26))

        tk.Frame(left, bg=COLORS["sidebar_divider"], height=1).pack(fill="x", pady=(0, 16))
        for feat in (
            "Catalogue, catégories & réservations intégrés",
            "Emprunts, prolongations et alertes de retard",
            "Import/Export CSV, Excel, JSON & Rapports PDF",
            "Sécurité bcrypt, rôles & journal d'audit",
        ):
            r = tk.Frame(left, bg=COLORS["navy"])
            r.pack(fill="x", pady=3)
            tk.Label(r, text="▪", bg=COLORS["navy"], fg=COLORS["gold"], font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 8))
            tk.Label(r, text=feat, bg=COLORS["navy"], fg="#DCE6F1", font=(FONT_FAMILY, 9), anchor="w").pack(side="left")

        tk.Label(left, text=f"BiblioDesk Édition Pro v{APP_VERSION}", bg=COLORS["navy"], fg=COLORS["sidebar_muted"], font=(FONT_FAMILY, 8), anchor="w").pack(side="bottom", fill="x")

        # Colonne droite : formulaire épuré
        right = tk.Frame(card, bg=COLORS["white"], padx=52, pady=48)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="Connexion", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 22, "bold"), anchor="w").pack(fill="x", pady=(12, 4))
        tk.Label(right, text="Identifiez-vous pour accéder à votre espace de gestion.", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 10), anchor="w").pack(fill="x", pady=(0, 28))

        tk.Label(right, text="Identifiant, matricule ou email", bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 5))
        id_box = tk.Frame(right, bg=COLORS["surface_input"], highlightthickness=1, highlightbackground=COLORS["border_strong"], highlightcolor=COLORS["navy"])
        id_box.pack(fill="x", pady=(0, 16))

        user_ico = IconManager.get_icon("user_gray.png")
        if user_ico is not None:
            ico_l = tk.Label(id_box, image=user_ico, bg=COLORS["surface_input"], padx=11)
            ico_l.image = user_ico  # type: ignore[attr-defined]
            ico_l.pack(side="left")

        self.identifier_var = tk.StringVar()
        self.identifier_entry = tk.Entry(
            id_box,
            textvariable=self.identifier_var,
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            insertbackground=COLORS["navy"],
            font=(FONT_FAMILY, 10),
        )
        self.identifier_entry.pack(side="left", fill="x", expand=True, padx=(2, 10), pady=10)

        tk.Label(right, text="Mot de passe", bg=COLORS["white"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 5))
        pwd_box = tk.Frame(right, bg=COLORS["surface_input"], highlightthickness=1, highlightbackground=COLORS["border_strong"], highlightcolor=COLORS["navy"])
        pwd_box.pack(fill="x", pady=(0, 10))

        lock_ico = IconManager.get_icon("lock_gray.png")
        if lock_ico is not None:
            ico_p = tk.Label(pwd_box, image=lock_ico, bg=COLORS["surface_input"], padx=11)
            ico_p.image = lock_ico  # type: ignore[attr-defined]
            ico_p.pack(side="left")

        self.password_var = tk.StringVar()
        self.password_entry = tk.Entry(
            pwd_box,
            textvariable=self.password_var,
            show="•",
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            insertbackground=COLORS["navy"],
            font=(FONT_FAMILY, 10),
        )
        self.password_entry.pack(side="left", fill="x", expand=True, padx=(2, 6), pady=10)

        self._eye_ico = IconManager.get_icon("eye.png")
        self._eye_off_ico = IconManager.get_icon("eye_off.png")
        self._eye_btn = tk.Label(pwd_box, image=self._eye_ico, bg=COLORS["surface_input"], padx=11, cursor="hand2")
        self._eye_btn.pack(side="right")
        self._eye_btn.bind("<Button-1>", lambda _e: self._toggle_password())

        self.error_var = tk.StringVar(value="")
        tk.Label(
            right,
            textvariable=self.error_var,
            bg=COLORS["white"],
            fg=COLORS["red"],
            font=(FONT_FAMILY, 9, "bold"),
            wraplength=390,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(4, 14))

        self.login_btn = tk.Button(
            right,
            text="Se connecter",
            command=self._handle_login,
            bg=COLORS["navy"],
            fg=COLORS["white"],
            activebackground=COLORS["navy_hover"],
            activeforeground=COLORS["white"],
            font=(FONT_FAMILY, 11, "bold"),
            relief="flat",
            bd=0,
            pady=11,
            cursor="hand2",
        )
        self.login_btn.pack(fill="x", pady=(0, 18))
        self.login_btn.bind("<Enter>", lambda _e: self.login_btn.configure(bg=COLORS["navy_hover"]))
        self.login_btn.bind("<Leave>", lambda _e: self.login_btn.configure(bg=COLORS["navy"]))

        reg_row = tk.Frame(right, bg=COLORS["white"])
        reg_row.pack()
        tk.Label(reg_row, text="Nouvel étudiant ? ", bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 10)).pack(side="left")
        reg_link = tk.Label(reg_row, text="Créer un compte", bg=COLORS["white"], fg=COLORS["blue_info"], font=(FONT_FAMILY, 10, "bold"), cursor="hand2")
        reg_link.pack(side="left")
        reg_link.bind("<Button-1>", lambda _e: self.on_go_register())

        self.identifier_entry.bind("<Return>", lambda _e: self.password_entry.focus_set())
        self.password_entry.bind("<Return>", lambda _e: self._handle_login())
        self.identifier_entry.focus_set()

    def _toggle_password(self) -> None:
        self._show_password = not self._show_password
        self.password_entry.configure(show="" if self._show_password else "•")
        icon = self._eye_off_ico if self._show_password else self._eye_ico
        if icon is not None:
            self._eye_btn.configure(image=icon)

    def _handle_login(self) -> None:
        self.error_var.set("")
        try:
            user = self.auth.login(self.identifier_var.get(), self.password_var.get())
            self.on_login_success(user)
        except (ValidationError, AuthenticationError, DatabaseError) as exc:
            self.error_var.set(str(exc))
        except Exception as exc:
            self.error_var.set(f"Erreur inattendue : {exc}")
