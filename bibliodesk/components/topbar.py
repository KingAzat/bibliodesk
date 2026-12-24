"""Barre supérieure AAA affichant le titre, la date du jour et le profil utilisateur."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from typing import Callable, Optional

from components.icons import IconManager
from config import COLORS, FONT_FAMILY
from utils.helpers import format_short_name, role_label

_FR_DAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
_FR_MONTHS = ["jan", "fév", "mar", "avr", "mai", "juin", "juil", "août", "sep", "oct", "nov", "déc"]


class Topbar(tk.Frame):
    """En-tête persistant sobre et élégant."""

    def __init__(
        self,
        parent: tk.Misc,
        on_profile_click: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["white"],
            height=64,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        self.pack_propagate(False)
        self._on_profile_click = on_profile_click

        left = tk.Frame(self, bg=COLORS["white"], padx=24)
        left.pack(side="left", fill="y")

        self._icon_lbl = tk.Label(left, bg=COLORS["white"])
        self._icon_lbl.pack(side="left", padx=(0, 10), pady=16)

        title_stack = tk.Frame(left, bg=COLORS["white"])
        title_stack.pack(side="left", pady=12)

        self._title_lbl = tk.Label(
            title_stack,
            text="Tableau de bord",
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 14, "bold"),
            anchor="w",
        )
        self._title_lbl.pack(anchor="w")

        self._subtitle_lbl = tk.Label(
            title_stack,
            text="",
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self._subtitle_lbl.pack(anchor="w")

        right = tk.Frame(self, bg=COLORS["white"], padx=22)
        right.pack(side="right", fill="y")

        today = date.today()
        date_str = f"{_FR_DAYS[today.weekday()]} {today.day} {_FR_MONTHS[today.month - 1]} {today.year}"
        tk.Label(
            right,
            text=date_str,
            bg=COLORS["surface_alt"],
            fg=COLORS["text_secondary"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=10,
            pady=4,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        ).pack(side="left", padx=(0, 16), pady=19)

        # Profil cliquable
        profile_box = tk.Frame(right, bg=COLORS["white"], cursor="hand2")
        profile_box.pack(side="left", pady=12)

        self._avatar_lbl = tk.Label(profile_box, bg=COLORS["white"], cursor="hand2")
        self._avatar_lbl.pack(side="left", padx=(0, 10))

        info_box = tk.Frame(profile_box, bg=COLORS["white"], cursor="hand2")
        info_box.pack(side="left")

        self._user_name_lbl = tk.Label(
            info_box,
            text="",
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="e",
            cursor="hand2",
        )
        self._user_name_lbl.pack(anchor="e")

        self._user_role_lbl = tk.Label(
            info_box,
            text="",
            bg=COLORS["sage_light"],
            fg=COLORS["sage"],
            font=(FONT_FAMILY, 7, "bold"),
            padx=6,
            pady=1,
            cursor="hand2",
        )
        self._user_role_lbl.pack(anchor="e", pady=(2, 0))

        for w in (profile_box, self._avatar_lbl, info_box, self._user_name_lbl, self._user_role_lbl):
            w.bind("<Button-1>", lambda _e: self._on_profile_click())

    def set_page(self, title: str, icon_filename: Optional[str] = None, subtitle: str = "") -> None:
        self._title_lbl.configure(text=title)
        self._subtitle_lbl.configure(text=subtitle)
        if icon_filename:
            icon = IconManager.get_icon(icon_filename)
            if icon is not None:
                self._icon_lbl.configure(image=icon)
                self._icon_lbl.image = icon  # type: ignore[attr-defined]
                return
        self._icon_lbl.configure(image="")

    def set_user(self, user: dict) -> None:
        short = format_short_name(user.get("prenom", ""), user.get("nom", ""))
        self._user_name_lbl.configure(text=short)
        role = user.get("role", "")
        self._user_role_lbl.configure(text=role_label(role))
        if role in {"super_admin", "admin"}:
            self._user_role_lbl.configure(bg=COLORS["gold_light"], fg=COLORS["gold_text"])
        else:
            self._user_role_lbl.configure(bg=COLORS["sage_light"], fg=COLORS["sage"])

        avatar = IconManager.load_avatar(user.get("photo"), size=32)
        self._avatar_lbl.configure(image=avatar)
        self._avatar_lbl.image = avatar  # type: ignore[attr-defined]
