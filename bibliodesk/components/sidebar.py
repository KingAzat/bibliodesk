"""Barre de navigation latérale AAA avec sections, badges de notification et survol fluide."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from components.icons import IconManager
from config import APP_VERSION, COLORS, FONT_FAMILY


class Sidebar(tk.Frame):
    """Menu latéral bleu marine profond (#0F2740) adapté au rôle."""

    def __init__(
        self,
        parent: tk.Misc,
        items: list[dict],
        on_navigate: Callable[[str], None],
        on_logout: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["navy"], width=236)
        self.pack_propagate(False)
        self._on_navigate = on_navigate
        self._on_logout = on_logout
        self._buttons: dict[str, dict] = {}
        self._active_key: str = ""

        # Marque BiblioDesk
        brand = tk.Frame(self, bg=COLORS["navy_deep"], padx=18, pady=16)
        brand.pack(fill="x")

        logo_sm = IconManager.get_icon("logo_sm.png")
        if logo_sm is not None:
            logo_lbl = tk.Label(brand, image=logo_sm, bg=COLORS["navy_deep"])
            logo_lbl.image = logo_sm  # type: ignore[attr-defined]
            logo_lbl.pack(side="left", padx=(0, 10))

        tbox = tk.Frame(brand, bg=COLORS["navy_deep"])
        tbox.pack(side="left", fill="x")
        name_row = tk.Frame(tbox, bg=COLORS["navy_deep"])
        name_row.pack(fill="x")
        tk.Label(name_row, text="Biblio", bg=COLORS["navy_deep"], fg=COLORS["white"], font=(FONT_FAMILY, 13, "bold")).pack(side="left")
        tk.Label(name_row, text="Desk", bg=COLORS["navy_deep"], fg=COLORS["gold"], font=(FONT_FAMILY, 13, "bold")).pack(side="left")
        tk.Label(tbox, text=f"Édition Pro  v{APP_VERSION}", bg=COLORS["navy_deep"], fg=COLORS["sidebar_muted"], font=(FONT_FAMILY, 7, "bold"), anchor="w").pack(fill="x")

        tk.Frame(self, bg=COLORS["gold"], height=2).pack(fill="x")

        # Zone de navigation scrollable si l'écran est très petit
        self._nav_container = tk.Frame(self, bg=COLORS["navy"], pady=6)
        self._nav_container.pack(fill="both", expand=True)

        for entry in items:
            if entry.get("section"):
                tk.Label(
                    self._nav_container,
                    text=entry["section"].upper(),
                    bg=COLORS["navy"],
                    fg=COLORS["sidebar_muted"],
                    font=(FONT_FAMILY, 7, "bold"),
                    anchor="w",
                    padx=20,
                    pady=6,
                ).pack(fill="x", pady=(6, 1))
            else:
                self._add_nav_item(entry["key"], entry["label"], entry["icon"])

        # Pied : Déconnexion
        tk.Frame(self, bg=COLORS["sidebar_divider"], height=1).pack(fill="x", padx=14, pady=(4, 4))
        self._add_logout_item()

    def _add_nav_item(self, key: str, label: str, icon_file: str) -> None:
        row = tk.Frame(self._nav_container, bg=COLORS["navy"], cursor="hand2")
        row.pack(fill="x", pady=1)

        accent = tk.Frame(row, bg=COLORS["navy"], width=4)
        accent.pack(side="left", fill="y")

        icon = IconManager.get_icon(icon_file)
        icon_lbl = tk.Label(row, image=icon, bg=COLORS["navy"], padx=8, pady=8, cursor="hand2")
        if icon is not None:
            icon_lbl.image = icon  # type: ignore[attr-defined]
        icon_lbl.pack(side="left", padx=(10, 4))

        text_lbl = tk.Label(
            row,
            text=label,
            bg=COLORS["navy"],
            fg=COLORS["sidebar_text"],
            font=(FONT_FAMILY, 9),
            anchor="w",
            pady=8,
            cursor="hand2",
        )
        text_lbl.pack(side="left", fill="x", expand=True)

        badge_lbl = tk.Label(
            row,
            text="",
            bg=COLORS["navy"],
            fg=COLORS["white"],
            font=(FONT_FAMILY, 7, "bold"),
            padx=6,
            pady=1,
            cursor="hand2",
        )
        badge_lbl.pack(side="right", padx=(0, 12))

        for w in (row, icon_lbl, text_lbl, badge_lbl):
            w.bind("<Button-1>", lambda _e, k=key: self._on_navigate(k))
            w.bind("<Enter>", lambda _e, k=key: self._on_hover(k, True))
            w.bind("<Leave>", lambda _e, k=key: self._on_hover(k, False))

        self._buttons[key] = {
            "row": row,
            "accent": accent,
            "icon": icon_lbl,
            "text": text_lbl,
            "badge": badge_lbl,
            "badge_count": 0,
            "badge_color": COLORS["red"],
        }

    def set_badge(self, key: str, count: int, color: Optional[str] = None) -> None:
        item = self._buttons.get(key)
        if not item:
            return
        item["badge_count"] = count
        if color:
            item["badge_color"] = color
        badge = item["badge"]
        if count > 0:
            badge.configure(text=str(count), bg=item["badge_color"], fg=COLORS["white"])
        else:
            bg = COLORS["navy_active"] if key == self._active_key else COLORS["navy"]
            badge.configure(text="", bg=bg)

    def _add_logout_item(self) -> None:
        row = tk.Frame(self, bg=COLORS["navy"], cursor="hand2")
        row.pack(fill="x", pady=(2, 12))

        icon = IconManager.get_icon("nav_logout.png")
        icon_lbl = tk.Label(row, image=icon, bg=COLORS["navy"], padx=8, pady=9, cursor="hand2")
        if icon is not None:
            icon_lbl.image = icon  # type: ignore[attr-defined]
        icon_lbl.pack(side="left", padx=(14, 4))

        text_lbl = tk.Label(
            row,
            text="Déconnexion",
            bg=COLORS["navy"],
            fg=COLORS["sidebar_text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
            pady=9,
            cursor="hand2",
        )
        text_lbl.pack(side="left", fill="x", expand=True)

        for w in (row, icon_lbl, text_lbl):
            w.bind("<Button-1>", lambda _e: self._on_logout())
            w.bind("<Enter>", lambda _e: self._set_logout_bg(COLORS["red"]))
            w.bind("<Leave>", lambda _e: self._set_logout_bg(COLORS["navy"]))

        self._logout_widgets = (row, icon_lbl, text_lbl)

    def _set_logout_bg(self, bg: str) -> None:
        for w in self._logout_widgets:
            w.configure(bg=bg)

    def _on_hover(self, key: str, entering: bool) -> None:
        if key == self._active_key:
            return
        bg = COLORS["navy_hover"] if entering else COLORS["navy"]
        item = self._buttons[key]
        item["row"].configure(bg=bg)
        item["accent"].configure(bg=bg)
        item["icon"].configure(bg=bg)
        item["text"].configure(bg=bg)
        if item["badge_count"] == 0:
            item["badge"].configure(bg=bg)

    def set_active(self, key: str) -> None:
        self._active_key = key
        for k, item in self._buttons.items():
            if k == key:
                bg = COLORS["navy_active"]
                item["row"].configure(bg=bg)
                item["accent"].configure(bg=COLORS["gold"])
                item["icon"].configure(bg=bg)
                item["text"].configure(bg=bg, fg=COLORS["white"], font=(FONT_FAMILY, 9, "bold"))
                if item["badge_count"] == 0:
                    item["badge"].configure(bg=bg)
            else:
                bg = COLORS["navy"]
                item["row"].configure(bg=bg)
                item["accent"].configure(bg=bg)
                item["icon"].configure(bg=bg)
                item["text"].configure(bg=bg, fg=COLORS["sidebar_text"], font=(FONT_FAMILY, 9))
                if item["badge_count"] == 0:
                    item["badge"].configure(bg=bg)
