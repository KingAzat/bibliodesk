"""Boîtes de dialogue modales, confirmations et notifications toast."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from components.icons import IconManager
from config import COLORS, FONT_FAMILY


class ToastNotification:
    """Bannière discrète de notification succès / erreur / info en haut à droite."""

    def __init__(self, parent: tk.Misc) -> None:
        self.parent = parent
        self._frame: Optional[tk.Frame] = None
        self._after_id: Optional[str] = None

    def show(self, message: str, kind: str = "success", duration_ms: int = 3800) -> None:
        self.hide()

        palette = {
            "success": (COLORS["sage"], COLORS["white"]),
            "error": (COLORS["red"], COLORS["white"]),
            "info": (COLORS["navy"], COLORS["white"]),
            "warning": (COLORS["gold"], COLORS["navy"]),
        }
        bg, fg = palette.get(kind, (COLORS["navy"], COLORS["white"]))

        self._frame = tk.Frame(
            self.parent,
            bg=bg,
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            padx=16,
            pady=10,
        )
        lbl = tk.Label(
            self._frame,
            text=message,
            bg=bg,
            fg=fg,
            font=(FONT_FAMILY, 10, "bold"),
            wraplength=420,
            justify="left",
        )
        lbl.pack(side="left")

        close_btn = tk.Label(
            self._frame,
            text="  ×",
            bg=bg,
            fg=fg,
            font=(FONT_FAMILY, 12, "bold"),
            cursor="hand2",
        )
        close_btn.pack(side="left", padx=(8, 0))
        close_btn.bind("<Button-1>", lambda _e: self.hide())

        self._frame.place(relx=0.985, y=16, anchor="ne")
        self._frame.lift()
        self._after_id = self.parent.after(duration_ms, self.hide)

    def hide(self) -> None:
        if self._after_id is not None:
            try:
                self.parent.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        if self._frame is not None:
            try:
                self._frame.destroy()
            except tk.TclError:
                pass
            self._frame = None


def _center_window(win: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    win.update_idletasks()
    try:
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + max(0, (pw - width) // 2)
        y = py + max(0, (ph - height) // 2)
    except tk.TclError:
        x = (win.winfo_screenwidth() - width) // 2
        y = (win.winfo_screenheight() - height) // 2
    win.geometry(f"{width}x{height}+{x}+{y}")


def confirm_dialog(
    parent: tk.Misc,
    message: str,
    title: str = "Confirmation",
    confirm_text: str = "Oui",
    cancel_text: str = "Non",
    danger: bool = False,
) -> bool:
    """Affiche une boîte de confirmation fidèle au storyboard (écran 9)."""
    result = {"value": False}

    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.configure(bg=COLORS["white"])
    dlg.resizable(False, False)
    dlg.transient(parent.winfo_toplevel())
    dlg.grab_set()

    # Corps
    body = tk.Frame(dlg, bg=COLORS["white"], padx=26, pady=24)
    body.pack(fill="both", expand=True)

    top_row = tk.Frame(body, bg=COLORS["white"])
    top_row.pack(fill="x", pady=(4, 20))

    icon = IconManager.get_icon("question_blue.png")
    if icon is not None:
        icon_lbl = tk.Label(top_row, image=icon, bg=COLORS["white"])
        icon_lbl.image = icon  # type: ignore[attr-defined]
        icon_lbl.pack(side="left", padx=(0, 14))

    msg_lbl = tk.Label(
        top_row,
        text=message,
        bg=COLORS["white"],
        fg=COLORS["text"],
        font=(FONT_FAMILY, 11),
        wraplength=310,
        justify="left",
    )
    msg_lbl.pack(side="left", fill="x", expand=True)

    btn_row = tk.Frame(body, bg=COLORS["white"])
    btn_row.pack(fill="x")

    def on_confirm() -> None:
        result["value"] = True
        dlg.destroy()

    def on_cancel() -> None:
        result["value"] = False
        dlg.destroy()

    confirm_bg = COLORS["red"] if danger else COLORS["blue_info"]
    confirm_hover = "#B93D3A" if danger else COLORS["navy_hover"]

    btn_yes = tk.Button(
        btn_row,
        text=confirm_text,
        command=on_confirm,
        bg=confirm_bg,
        fg=COLORS["white"],
        activebackground=confirm_hover,
        activeforeground=COLORS["white"],
        font=(FONT_FAMILY, 10, "bold"),
        relief="flat",
        bd=0,
        width=11,
        pady=7,
        cursor="hand2",
    )
    btn_no = tk.Button(
        btn_row,
        text=cancel_text,
        command=on_cancel,
        bg="#E9ECEF",
        fg=COLORS["text"],
        activebackground="#D8DCE0",
        font=(FONT_FAMILY, 10, "bold"),
        relief="flat",
        bd=0,
        width=11,
        pady=7,
        cursor="hand2",
    )

    btn_container = tk.Frame(btn_row, bg=COLORS["white"])
    btn_container.pack(anchor="center")
    btn_yes.pack(in_=btn_container, side="left", padx=(0, 10))
    btn_no.pack(in_=btn_container, side="left")

    dlg.bind("<Return>", lambda _e: on_confirm())
    dlg.bind("<Escape>", lambda _e: on_cancel())
    dlg.protocol("WM_DELETE_WINDOW", on_cancel)

    _center_window(dlg, parent, 440, 175)
    dlg.focus_force()
    parent.wait_window(dlg)
    return result["value"]


class ModalDialog(tk.Toplevel):
    """Fenêtre modale homogène pour les formulaires d'ajout/modification/détails."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        width: int = 560,
        height: int = 540,
        on_submit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["white"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._on_submit = on_submit

        # En-tête bleu marine
        header = tk.Frame(self, bg=COLORS["navy"], padx=22, pady=14)
        header.pack(fill="x")
        tk.Label(
            header,
            text=title,
            bg=COLORS["navy"],
            fg=COLORS["white"],
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")

        # Corps du formulaire
        self.body = tk.Frame(self, bg=COLORS["white"], padx=24, pady=18)
        self.body.pack(fill="both", expand=True)

        # Zone erreur inline
        self.error_var = tk.StringVar(value="")
        self.error_label = tk.Label(
            self,
            textvariable=self.error_var,
            bg=COLORS["white"],
            fg=COLORS["red"],
            font=(FONT_FAMILY, 9, "bold"),
            wraplength=width - 48,
            justify="left",
        )
        self.error_label.pack(fill="x", padx=24)

        # Pied de modale
        self.footer = tk.Frame(
            self,
            bg=COLORS["surface_alt"],
            padx=24,
            pady=12,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        self.footer.pack(fill="x", side="bottom")

        self.bind("<Escape>", lambda _e: self.destroy())
        _center_window(self, parent, width, height)

    def set_error(self, message: str) -> None:
        self.error_var.set(message)

    def clear_error(self) -> None:
        self.error_var.set("")

    def add_footer_buttons(
        self,
        submit_text: str = "Enregistrer",
        cancel_text: str = "Annuler",
        on_submit: Optional[Callable[[], None]] = None,
        show_submit: bool = True,
    ) -> None:
        cb = on_submit or self._on_submit
        btn_cancel = tk.Button(
            self.footer,
            text=cancel_text,
            command=self.destroy,
            bg="#E5E7EB",
            fg=COLORS["text"],
            activebackground="#D1D5DB",
            font=(FONT_FAMILY, 10),
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        )
        btn_cancel.pack(side="right")

        if show_submit and cb is not None:
            btn_save = tk.Button(
                self.footer,
                text=submit_text,
                command=cb,
                bg=COLORS["navy"],
                fg=COLORS["white"],
                activebackground=COLORS["navy_hover"],
                activeforeground=COLORS["white"],
                font=(FONT_FAMILY, 10, "bold"),
                relief="flat",
                padx=18,
                pady=6,
                cursor="hand2",
            )
            btn_save.pack(side="right", padx=(0, 10))
