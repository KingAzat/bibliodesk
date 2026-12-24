"""Tableau de données AAA paginé, triable avec indicateurs, menu contextuel et état vide."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional

from config import COLORS, FONT_FAMILY, ITEMS_PER_PAGE


class DataTable(tk.Frame):
    """Tableau Treeview stylisé avec tri ▲/▼, menu clic-droit, pagination et état vide."""

    def __init__(
        self,
        parent: tk.Misc,
        columns: list[dict[str, Any]],
        page_size: int = ITEMS_PER_PAGE,
        on_select: Optional[Callable[[Optional[dict]], None]] = None,
        on_double_click: Optional[Callable[[dict], None]] = None,
        context_menu_builder: Optional[Callable[[dict], list[Optional[tuple[str, Callable[[], None]]]]]] = None,
        empty_message: str = "Aucune donnée à afficher.",
        show_pagination: bool = True,
    ) -> None:
        super().__init__(parent, bg=COLORS["white"])
        self._columns = columns
        self._page_size = page_size
        self._on_select = on_select
        self._on_double_click = on_double_click
        self._context_menu_builder = context_menu_builder
        self._empty_message = empty_message
        self._show_pagination = show_pagination

        self._all_rows: list[dict] = []
        self._row_by_iid: dict[str, dict] = {}
        self._current_page = 1
        self._sort_col: Optional[str] = None
        self._sort_reverse = False

        self._build_ui()

    def _build_ui(self) -> None:
        table_wrap = tk.Frame(
            self,
            bg=COLORS["white"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        table_wrap.pack(fill="both", expand=True)

        col_ids = [c["key"] for c in self._columns]
        self.tree = ttk.Treeview(
            table_wrap,
            columns=col_ids,
            show="headings",
            style="Biblio.Treeview",
            selectmode="browse",
        )

        vsb = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        for col in self._columns:
            key = col["key"]
            self.tree.heading(
                key,
                text=col["label"],
                anchor=col.get("anchor", "w"),
                command=lambda k=key: self._sort_by(k),
            )
            self.tree.column(
                key,
                width=col.get("width", 120),
                minwidth=col.get("minwidth", 56),
                anchor=col.get("anchor", "w"),
                stretch=col.get("stretch", True),
            )

        self.tree.tag_configure("even", background=COLORS["white"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])
        self.tree.tag_configure("badge_ok", foreground=COLORS["sage"])
        self.tree.tag_configure("badge_warn", foreground=COLORS["gold_text"])
        self.tree.tag_configure("badge_danger", foreground=COLORS["red"])
        self.tree.tag_configure("badge_info", foreground=COLORS["blue_info"])
        self.tree.tag_configure("badge_purple", foreground=COLORS["purple"])
        self.tree.tag_configure("badge_muted", foreground=COLORS["gray"])

        self._empty_frame = tk.Frame(table_wrap, bg=COLORS["white"])
        tk.Label(
            self._empty_frame,
            text=self._empty_message,
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 10),
        ).pack(expand=True)

        self.tree.bind("<<TreeviewSelect>>", self._handle_select)
        self.tree.bind("<Double-1>", self._handle_double_click)
        self.tree.bind("<Button-3>", self._handle_right_click)

        self._pag_bar = tk.Frame(self, bg=COLORS["white"], pady=8)
        if self._show_pagination:
            self._pag_bar.pack(fill="x")

        self._info_lbl = tk.Label(
            self._pag_bar,
            text="",
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
        )
        self._info_lbl.pack(side="left")

        self._pages_box = tk.Frame(self._pag_bar, bg=COLORS["white"])
        self._pages_box.pack(side="right")

    def set_data(self, rows: list[dict], reset_page: bool = True) -> None:
        self._all_rows = list(rows)
        if reset_page:
            self._current_page = 1
        self._render()

    def get_selected(self) -> Optional[dict]:
        sel = self.tree.selection()
        if not sel:
            return None
        return self._row_by_iid.get(sel[0])

    def _update_heading_indicators(self) -> None:
        for col in self._columns:
            key = col["key"]
            label = col["label"]
            if key == self._sort_col:
                arrow = " ▼" if self._sort_reverse else " ▲"
                self.tree.heading(key, text=f"{label}{arrow}")
            else:
                self.tree.heading(key, text=label)

    def _sort_by(self, col_key: str) -> None:
        if self._sort_col == col_key:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col_key
            self._sort_reverse = False

        def sort_val(item: dict):
            raw = item.get(col_key, "")
            if raw is None:
                return (1, "")
            if isinstance(raw, (int, float)):
                return (0, raw)
            return (1, str(raw).lower())

        self._all_rows.sort(key=sort_val, reverse=self._sort_reverse)
        self._current_page = 1
        self._update_heading_indicators()
        self._render()

    def _render(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._row_by_iid.clear()

        total = len(self._all_rows)
        if total == 0:
            self._empty_frame.place(relx=0, rely=0.14, relwidth=0.98, relheight=0.82)
            self._info_lbl.configure(text="0 élément")
            self._render_pagination_buttons(1)
            if self._on_select:
                self._on_select(None)
            return

        self._empty_frame.place_forget()
        total_pages = max(1, (total + self._page_size - 1) // self._page_size)
        if self._current_page > total_pages:
            self._current_page = total_pages

        if self._show_pagination:
            start = (self._current_page - 1) * self._page_size
            end = min(start + self._page_size, total)
            visible = self._all_rows[start:end]
            self._info_lbl.configure(
                text=f"Affichage {start + 1}–{end} sur {total} élément(s)"
            )
        else:
            visible = self._all_rows
            self._info_lbl.configure(text=f"{total} élément(s)")

        for idx, row in enumerate(visible):
            values = [row.get(c["key"], "") for c in self._columns]
            tags = ["even" if idx % 2 == 0 else "odd"]
            if row.get("_tag"):
                tags.append(row["_tag"])
            iid = self.tree.insert("", "end", values=values, tags=tuple(tags))
            self._row_by_iid[iid] = row

        self._render_pagination_buttons(total_pages)
        if self._on_select:
            self._on_select(None)

    def _render_pagination_buttons(self, total_pages: int) -> None:
        for w in self._pages_box.winfo_children():
            w.destroy()
        if not self._show_pagination or total_pages <= 1:
            return

        def make_btn(label: str, target_page: int, active: bool = False, disabled: bool = False):
            bg = COLORS["navy"] if active else COLORS["gray_light"]
            fg = COLORS["white"] if active else (COLORS["gray"] if disabled else COLORS["text"])
            btn = tk.Button(
                self._pages_box,
                text=label,
                bg=bg,
                fg=fg,
                relief="flat",
                bd=0,
                font=(FONT_FAMILY, 9, "bold" if active else "normal"),
                padx=9,
                pady=3,
                cursor="arrow" if disabled else "hand2",
                state="disabled" if disabled else "normal",
                command=lambda p=target_page: self._go_to_page(p),
            )
            btn.pack(side="left", padx=2)

        make_btn("‹", max(1, self._current_page - 1), disabled=self._current_page == 1)
        start_p = max(1, self._current_page - 2)
        end_p = min(total_pages, start_p + 4)
        start_p = max(1, end_p - 4)
        for p in range(start_p, end_p + 1):
            make_btn(str(p), p, active=(p == self._current_page))
        make_btn("›", min(total_pages, self._current_page + 1), disabled=self._current_page == total_pages)

    def _go_to_page(self, page: int) -> None:
        self._current_page = page
        self._render()

    def _handle_select(self, _event) -> None:
        if self._on_select:
            self._on_select(self.get_selected())

    def _handle_double_click(self, _event) -> None:
        if self._on_double_click:
            row = self.get_selected()
            if row is not None:
                self._on_double_click(row)

    def _handle_right_click(self, event) -> None:
        if not self._context_menu_builder:
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        self.tree.selection_set(iid)
        row = self._row_by_iid.get(iid)
        if row is None:
            return
        items = self._context_menu_builder(row)
        if not items:
            return
        menu = tk.Menu(self, tearoff=0, font=(FONT_FAMILY, 9), bg=COLORS["white"], fg=COLORS["text"])
        for entry in items:
            if entry is None:
                menu.add_separator()
            else:
                lbl, cb = entry
                menu.add_command(label=lbl, command=cb)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
