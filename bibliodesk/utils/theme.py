"""Système de thème ttk et fabrique de boutons homogènes AAA pour BiblioDesk."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from components.icons import IconManager
from config import COLORS, FONT_FAMILY


def apply_bibliodesk_theme(root: tk.Misc) -> None:
    """Configure les styles ttk globaux selon la palette éditoriale BiblioDesk."""
    style = ttk.Style(root)

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["surface_input"],
        background=COLORS["white"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_strong"],
        arrowcolor=COLORS["navy"],
        padding=(8, 5),
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["surface_input"]), ("focus", COLORS["white"])],
        bordercolor=[("focus", COLORS["navy"])],
    )

    style.configure(
        "TEntry",
        fieldbackground=COLORS["surface_input"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_strong"],
        insertcolor=COLORS["navy"],
        padding=(8, 5),
    )

    style.configure(
        "Biblio.Treeview",
        background=COLORS["white"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["white"],
        rowheight=36,
        font=(FONT_FAMILY, 9),
        borderwidth=0,
    )
    style.configure(
        "Biblio.Treeview.Heading",
        background="#EDF1F5",
        foreground=COLORS["navy"],
        font=(FONT_FAMILY, 9, "bold"),
        relief="flat",
        padding=(10, 9),
        borderwidth=0,
    )
    style.map(
        "Biblio.Treeview.Heading",
        background=[("active", "#E2E8F0")],
    )
    style.map(
        "Biblio.Treeview",
        background=[("selected", COLORS["row_selected"])],
        foreground=[("selected", COLORS["navy_deep"])],
    )

    style.configure(
        "Biblio.TNotebook",
        background=COLORS["bg"],
        borderwidth=0,
        tabmargins=[0, 0, 0, 0],
    )
    style.configure(
        "Biblio.TNotebook.Tab",
        background=COLORS["gray_light"],
        foreground=COLORS["text_secondary"],
        font=(FONT_FAMILY, 10, "bold"),
        padding=(18, 9),
        borderwidth=0,
    )
    style.map(
        "Biblio.TNotebook.Tab",
        background=[("selected", COLORS["white"]), ("active", COLORS["navy_tint"])],
        foreground=[("selected", COLORS["navy"])],
    )

    style.configure(
        "Biblio.Horizontal.TProgressbar",
        troughcolor=COLORS["gray_light"],
        background=COLORS["sage"],
        bordercolor=COLORS["gray_light"],
        thickness=8,
    )


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    variant: str = "primary",
    icon_name: Optional[str] = None,
    padx: int = 13,
    pady: int = 6,
    font_size: int = 9,
    bold: bool = True,
    state: str = "normal",
) -> tk.Button:
    """Crée un bouton plat BiblioDesk avec gestion fluide du survol."""
    variants = {
        "primary": (COLORS["navy"], COLORS["navy_hover"], COLORS["white"]),
        "info": (COLORS["blue_info"], COLORS["blue_info_hover"], COLORS["white"]),
        "sage": (COLORS["sage"], COLORS["sage_hover"], COLORS["white"]),
        "gold": (COLORS["gold"], COLORS["gold_hover"], COLORS["navy_deep"]),
        "danger": (COLORS["red"], COLORS["red_hover"], COLORS["white"]),
        "ghost": (COLORS["gray_light"], COLORS["gray_hover"], COLORS["navy"]),
        "outline": (COLORS["white"], COLORS["navy_tint"], COLORS["navy"]),
    }
    bg, hover_bg, fg = variants.get(variant, variants["primary"])

    ico = IconManager.get_icon(icon_name) if icon_name else None
    label = f" {text}" if (ico is not None and text) else text
    kwargs = {
        "text": label,
        "command": command,
        "bg": bg,
        "fg": fg,
        "activebackground": hover_bg,
        "activeforeground": fg,
        "disabledforeground": "#9AA5B1",
        "font": (FONT_FAMILY, font_size, "bold" if bold else "normal"),
        "relief": "flat",
        "bd": 0,
        "padx": padx,
        "pady": pady,
        "state": state,
        "cursor": "hand2" if state == "normal" else "arrow",
    }
    if variant == "outline":
        kwargs["highlightthickness"] = 1
        kwargs["highlightbackground"] = COLORS["border_strong"]
    if ico is not None:
        kwargs["image"] = ico
        kwargs["compound"] = "left"

    btn = tk.Button(parent, **kwargs)
    if ico is not None:
        btn.image = ico  # type: ignore[attr-defined]

    def _enter(_e) -> None:
        if str(btn.cget("state")) == "normal":
            btn.configure(bg=hover_bg)

    def _leave(_e) -> None:
        if str(btn.cget("state")) == "normal":
            btn.configure(bg=bg)

    btn.bind("<Enter>", _enter)
    btn.bind("<Leave>", _leave)
    return btn
