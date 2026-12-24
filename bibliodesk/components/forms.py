"""Composants de formulaires AAA : champs libellés, recherche en direct et sélecteurs filtrables."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from components.icons import IconManager
from config import COLORS, FONT_FAMILY


class SearchBar(tk.Frame):
    """Barre de recherche en direct avec texte indicatif (placeholder), debounce et bouton effacer."""

    def __init__(
        self,
        parent: tk.Misc,
        placeholder: str = "Rechercher...",
        on_search: Optional[Callable[[str], None]] = None,
        debounce_ms: int = 250,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["surface_input"],
            highlightthickness=1,
            highlightbackground=COLORS["border_strong"],
            highlightcolor=COLORS["navy"],
        )
        self._placeholder = placeholder
        self._on_search = on_search
        self._debounce_ms = debounce_ms
        self._has_placeholder = False
        self._after_id: Optional[str] = None

        ico = IconManager.get_icon("search.png")
        if ico is not None:
            ico_lbl = tk.Label(self, image=ico, bg=COLORS["surface_input"], padx=9)
            ico_lbl.image = ico  # type: ignore[attr-defined]
            ico_lbl.pack(side="left")

        self.var = tk.StringVar()
        self.entry = tk.Entry(
            self,
            textvariable=self.var,
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            insertbackground=COLORS["navy"],
            font=(FONT_FAMILY, 9),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 4), pady=7)

        self._clear_btn = tk.Label(
            self,
            text="×",
            bg=COLORS["surface_input"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 12, "bold"),
            padx=8,
            cursor="hand2",
        )
        self._clear_btn.bind("<Button-1>", lambda _e: self.clear())

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry.bind("<Return>", lambda _e: self._trigger_now())
        self.var.trace_add("write", self._on_var_change)

        self._show_placeholder()

    def _show_placeholder(self) -> None:
        if not self.var.get():
            self._has_placeholder = True
            self.entry.configure(fg=COLORS["gray"])
            self.var.set(self._placeholder)
            self._clear_btn.pack_forget()

    def _on_focus_in(self, _e) -> None:
        self.configure(bg=COLORS["white"], highlightbackground=COLORS["navy"])
        self.entry.configure(bg=COLORS["white"])
        self._clear_btn.configure(bg=COLORS["white"])
        if self._has_placeholder:
            self._has_placeholder = False
            self.entry.configure(fg=COLORS["text"])
            self.var.set("")

    def _on_focus_out(self, _e) -> None:
        self.configure(bg=COLORS["surface_input"], highlightbackground=COLORS["border_strong"])
        self.entry.configure(bg=COLORS["surface_input"])
        self._clear_btn.configure(bg=COLORS["surface_input"])
        if not self.var.get().strip():
            self._show_placeholder()

    def _on_var_change(self, *_args) -> None:
        if self._has_placeholder:
            return
        val = self.var.get()
        if val:
            self._clear_btn.pack(side="right")
        else:
            self._clear_btn.pack_forget()
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
        self._after_id = self.after(self._debounce_ms, self._trigger_now)

    def _trigger_now(self) -> None:
        self._after_id = None
        if self._on_search is not None:
            self._on_search(self.get())

    def get(self) -> str:
        if self._has_placeholder:
            return ""
        return self.var.get().strip()

    def clear(self) -> None:
        self._has_placeholder = False
        self.entry.configure(fg=COLORS["text"])
        self.var.set("")
        self.entry.focus_set()
        self._trigger_now()

    def focus_input(self) -> None:
        self.entry.focus_set()


class SearchableSelector(tk.Frame):
    """Sélecteur avec recherche instantanée intégrée (idéal pour grandes listes de livres/étudiants)."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        options: list[tuple[str, object]],
        required: bool = False,
        selected_value: Optional[object] = None,
        list_height: int = 5,
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        title = f"{label} *" if required else label
        tk.Label(
            self,
            text=title,
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self._all_options = list(options)
        self._visible_options: list[tuple[str, object]] = []
        self._selected_value: Optional[object] = selected_value

        self._filter_var = tk.StringVar()
        self._filter_entry = ttk.Entry(self, textvariable=self._filter_var, font=(FONT_FAMILY, 9))
        self._filter_entry.pack(fill="x", pady=(0, 3))

        list_wrap = tk.Frame(
            self,
            bg=COLORS["white"],
            highlightthickness=1,
            highlightbackground=COLORS["border_strong"],
        )
        list_wrap.pack(fill="x")

        self._listbox = tk.Listbox(
            list_wrap,
            height=list_height,
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            selectbackground=COLORS["navy"],
            selectforeground=COLORS["white"],
            font=(FONT_FAMILY, 9),
            exportselection=False,
        )
        vsb = ttk.Scrollbar(list_wrap, orient="vertical", command=self._listbox.yview)
        self._listbox.configure(yscrollcommand=vsb.set)
        self._listbox.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self._listbox.bind("<<ListboxSelect>>", self._on_listbox_select)
        self._filter_var.trace_add("write", lambda *_: self._refresh_list())
        self._refresh_list()

    def _refresh_list(self) -> None:
        query = self._filter_var.get().strip().lower()
        self._listbox.delete(0, "end")
        self._visible_options = [
            (lbl, val) for lbl, val in self._all_options if not query or query in lbl.lower()
        ]
        sel_idx = 0
        found = False
        for i, (lbl, val) in enumerate(self._visible_options):
            self._listbox.insert("end", lbl)
            if self._selected_value is not None and val == self._selected_value:
                sel_idx = i
                found = True
        if self._visible_options:
            self._listbox.selection_set(sel_idx)
            self._listbox.see(sel_idx)
            if not found:
                self._selected_value = self._visible_options[sel_idx][1]
        else:
            self._selected_value = None

    def _on_listbox_select(self, _e) -> None:
        sel = self._listbox.curselection()
        if sel and sel[0] < len(self._visible_options):
            self._selected_value = self._visible_options[sel[0]][1]

    def get_value(self) -> Optional[object]:
        return self._selected_value


class LabeledEntry(tk.Frame):
    """Champ texte avec libellé clair et bordure épurée."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        required: bool = False,
        initial: str = "",
        readonly: bool = False,
        **entry_kwargs,
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        title = f"{label} *" if required else label
        tk.Label(
            self,
            text=title,
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.var = tk.StringVar(value=initial)
        self.entry = ttk.Entry(self, textvariable=self.var, font=(FONT_FAMILY, 10), **entry_kwargs)
        if readonly:
            self.entry.configure(state="readonly")
        self.entry.pack(fill="x", ipady=3)

    def get(self) -> str:
        return self.var.get()

    def set(self, value: str) -> None:
        self.var.set(value)


class LabeledPasswordEntry(tk.Frame):
    """Champ mot de passe avec bouton œil afficher/masquer."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        required: bool = False,
        placeholder_hint: str = "",
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        title = f"{label} *" if required else label
        top = tk.Frame(self, bg=COLORS["white"])
        top.pack(fill="x", pady=(0, 4))
        tk.Label(
            top,
            text=title,
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(side="left")
        if placeholder_hint:
            tk.Label(
                top,
                text=f" ({placeholder_hint})",
                bg=COLORS["white"],
                fg=COLORS["text_muted"],
                font=(FONT_FAMILY, 8),
            ).pack(side="left")

        box = tk.Frame(
            self,
            bg=COLORS["surface_input"],
            highlightthickness=1,
            highlightbackground=COLORS["border_strong"],
            highlightcolor=COLORS["navy"],
        )
        box.pack(fill="x")

        self.var = tk.StringVar()
        self._visible = False
        self.entry = tk.Entry(
            box,
            textvariable=self.var,
            show="•",
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            insertbackground=COLORS["navy"],
            font=(FONT_FAMILY, 10),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(8, 4), pady=6)

        self._eye_icon = IconManager.get_icon("eye.png")
        self._eye_off_icon = IconManager.get_icon("eye_off.png")
        self._toggle_btn = tk.Label(
            box,
            image=self._eye_icon,
            bg=COLORS["surface_input"],
            cursor="hand2",
            padx=6,
        )
        self._toggle_btn.pack(side="right")
        self._toggle_btn.bind("<Button-1>", lambda _e: self.toggle())

    def toggle(self) -> None:
        self._visible = not self._visible
        self.entry.configure(show="" if self._visible else "•")
        icon = self._eye_off_icon if self._visible else self._eye_icon
        if icon is not None:
            self._toggle_btn.configure(image=icon)

    def get(self) -> str:
        return self.var.get()

    def set(self, value: str) -> None:
        self.var.set(value)


class LabeledCombobox(tk.Frame):
    """Liste déroulante libellée avec association libellé -> valeur."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        options: list[tuple[str, object]],
        required: bool = False,
        selected_value: Optional[object] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        title = f"{label} *" if required else label
        tk.Label(
            self,
            text=title,
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self._label_to_val: dict[str, object] = {}
        self._val_to_label: dict[object, str] = {}
        labels: list[str] = []
        for lbl, val in options:
            self._label_to_val[lbl] = val
            self._val_to_label[val] = lbl
            labels.append(lbl)

        self.var = tk.StringVar()
        self.combo = ttk.Combobox(
            self,
            textvariable=self.var,
            values=labels,
            state="readonly",
            font=(FONT_FAMILY, 10),
        )
        self.combo.pack(fill="x", ipady=2)

        if selected_value is not None and selected_value in self._val_to_label:
            self.var.set(self._val_to_label[selected_value])
        elif labels:
            self.var.set(labels[0])

    def set_options(
        self, options: list[tuple[str, object]], selected_value: Optional[object] = None
    ) -> None:
        self._label_to_val.clear()
        self._val_to_label.clear()
        labels = []
        for lbl, val in options:
            self._label_to_val[lbl] = val
            self._val_to_label[val] = lbl
            labels.append(lbl)
        self.combo.configure(values=labels)
        if selected_value is not None and selected_value in self._val_to_label:
            self.var.set(self._val_to_label[selected_value])
        elif labels:
            self.var.set(labels[0])
        else:
            self.var.set("")

    def get_value(self) -> Optional[object]:
        return self._label_to_val.get(self.var.get())


class LabeledText(tk.Frame):
    """Zone de texte multi-lignes propre avec bordure discrète."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        height: int = 3,
        initial: str = "",
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        tk.Label(
            self,
            text=label,
            bg=COLORS["white"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        border = tk.Frame(
            self,
            bg=COLORS["surface_input"],
            highlightthickness=1,
            highlightbackground=COLORS["border_strong"],
            highlightcolor=COLORS["navy"],
        )
        border.pack(fill="both", expand=True)

        self.text = tk.Text(
            border,
            height=height,
            wrap="word",
            bd=0,
            relief="flat",
            bg=COLORS["surface_input"],
            fg=COLORS["text"],
            insertbackground=COLORS["navy"],
            font=(FONT_FAMILY, 10),
            padx=8,
            pady=6,
        )
        self.text.pack(fill="both", expand=True)
        if initial:
            self.text.insert("1.0", initial)

    def get(self) -> str:
        return self.text.get("1.0", "end-1c").strip()

    def set(self, value: str) -> None:
        self.text.delete("1.0", "end")
        if value:
            self.text.insert("1.0", value)
