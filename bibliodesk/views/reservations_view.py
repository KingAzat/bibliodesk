"""Vue de gestion des réservations / demandes d'emprunt."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import ModalDialog, confirm_dialog
from components.forms import LabeledText, SearchBar, SearchableSelector
from config import COLORS, FONT_FAMILY
from controllers.auth_controller import AuthController
from controllers.livre_controller import LivreController
from controllers.reservation_controller import ReservationController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseError
from utils.helpers import format_code, format_date_fr, format_datetime_fr, statut_reservation_label, truncate_text
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class ReservationsView(tk.Frame):
    """Demandes de réservation côté étudiant et validation/conversion 1-clic côté admin."""

    def __init__(
        self,
        parent: tk.Misc,
        auth_controller: AuthController,
        reservation_controller: ReservationController,
        livre_controller: LivreController,
        utilisateur_controller: UtilisateurController,
        notify: Callable[[str, str], None],
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.auth = auth_controller
        self.res_ctrl = reservation_controller
        self.livre_ctrl = livre_controller
        self.user_ctrl = utilisateur_controller
        self.notify = notify
        self.on_data_changed = on_data_changed
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        is_admin = self.auth.is_admin()
        card = tk.Frame(self, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=22, pady=18)
        card.pack(fill="both", expand=True, padx=24, pady=18)

        toolbar = tk.Frame(card, bg=COLORS["white"])
        toolbar.pack(fill="x", pady=(0, 12))

        self.search_bar = SearchBar(toolbar, "Rechercher une réservation, un livre ou un étudiant...", on_search=lambda _q: self.refresh())
        self.search_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.statut_var = tk.StringVar(value="Tous les statuts")
        st_cb = ttk.Combobox(
            toolbar,
            textvariable=self.statut_var,
            values=["Tous les statuts", "En attente", "Validée", "Convertie", "Annulée", "Expirée"],
            state="readonly",
            width=18,
        )
        st_cb.pack(side="left", padx=(0, 8))
        st_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(toolbar, "Actualiser", self.refresh, variant="ghost", icon_name="refresh_navy.png").pack(side="left", padx=(0, 8))
        make_button(toolbar, "Nouvelle réservation", self._open_new_dialog, variant="info", icon_name="plus_white.png").pack(side="right")

        action_bar = tk.Frame(card, bg=COLORS["white"])
        action_bar.pack(fill="x", pady=(0, 8))

        self.sel_var = tk.StringVar(value="Sélectionnez une réservation.")
        tk.Label(action_bar, textvariable=self.sel_var, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 9)).pack(side="left")

        btn_box = tk.Frame(action_bar, bg=COLORS["white"])
        btn_box.pack(side="right")

        self.btn_validate: Optional[tk.Button] = None
        self.btn_convert: Optional[tk.Button] = None
        if is_admin:
            self.btn_validate = make_button(btn_box, "Valider", self._validate_selected, variant="outline", pady=4, state="disabled")
            self.btn_validate.pack(side="left", padx=(0, 6))
            self.btn_convert = make_button(btn_box, "Convertir en emprunt", self._convert_selected, variant="sage", icon_name="check_white.png", pady=4, state="disabled")
            self.btn_convert.pack(side="left", padx=(0, 6))

        self.btn_cancel = make_button(btn_box, "Annuler", self._cancel_selected, variant="danger", pady=4, state="disabled")
        self.btn_cancel.pack(side="left")

        cols = [
            {"key": "code", "label": "ID", "width": 78, "anchor": "center", "stretch": False},
            {"key": "etudiant", "label": "Étudiant", "width": 195, "anchor": "w"},
            {"key": "livre", "label": "Livre demandé", "width": 235, "anchor": "w"},
            {"key": "dispo", "label": "Stock", "width": 65, "anchor": "center", "stretch": False},
            {"key": "date_res", "label": "Demandée le", "width": 125, "anchor": "center"},
            {"key": "exp", "label": "Expire le", "width": 95, "anchor": "center"},
            {"key": "statut", "label": "Statut", "width": 95, "anchor": "center"},
            {"key": "notes", "label": "Notes", "width": 160, "anchor": "w"},
        ]

        self.table = DataTable(
            card,
            columns=cols,
            on_select=self._on_select,
            empty_message="Aucune réservation trouvée.",
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        st_map = {
            "En attente": "en_attente",
            "Validée": "validee",
            "Convertie": "convertie",
            "Annulée": "annulee",
            "Expirée": "expiree",
        }
        try:
            items = self.res_ctrl.list_reservations(
                search=self.search_bar.get(),
                statut=st_map.get(self.statut_var.get()),
            )
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return

        rows = []
        for r in items:
            st = r["statut"]
            tag = (
                "badge_warn" if st == "en_attente"
                else ("badge_ok" if st == "validee"
                else ("badge_info" if st == "convertie" else "badge_muted"))
            )
            rows.append(
                {
                    "code": format_code("RES", r["id"]),
                    "etudiant": f"{r['etudiant_prenom']} {r['etudiant_nom']} ({r.get('etudiant_matricule') or ''})",
                    "livre": truncate_text(r["livre_titre"], 38),
                    "dispo": r["livre_disponible"],
                    "date_res": format_datetime_fr(r["date_reservation"]),
                    "exp": format_date_fr(r["date_expiration"]),
                    "statut": statut_reservation_label(st),
                    "notes": truncate_text(r.get("notes") or "—", 28),
                    "_tag": tag,
                    "_raw": r,
                }
            )
        self.table.set_data(rows)

    def _on_select(self, row: Optional[dict]) -> None:
        if not row:
            self.btn_cancel.configure(state="disabled")
            if self.btn_validate:
                self.btn_validate.configure(state="disabled")
            if self.btn_convert:
                self.btn_convert.configure(state="disabled")
            self.sel_var.set("Sélectionnez une réservation.")
            return

        r = row["_raw"]
        st = r["statut"]
        can_cancel = st in {"en_attente", "validee"}
        self.btn_cancel.configure(state="normal" if can_cancel else "disabled")
        if self.btn_validate:
            self.btn_validate.configure(state="normal" if st == "en_attente" else "disabled")
        if self.btn_convert:
            self.btn_convert.configure(state="normal" if st in {"en_attente", "validee"} else "disabled")
        self.sel_var.set(f"{format_code('RES', r['id'])} — {r['livre_titre']} ({statut_reservation_label(st)})")

    def _open_new_dialog(self) -> None:
        try:
            books = self.livre_ctrl.list_books()
            students = self.user_ctrl.list_students(statut="actif") if self.auth.is_admin() else []
        except (DatabaseError, AuthorizationError) as exc:
            self.notify(str(exc), "error")
            return
        if not books:
            self.notify("Aucun livre disponible dans le catalogue.", "warning")
            return

        dlg = ModalDialog(self, "Nouvelle réservation de livre", width=540, height=540 if self.auth.is_admin() else 410)
        student_sel = None
        if self.auth.is_admin():
            student_sel = SearchableSelector(
                dlg.body,
                "Étudiant",
                options=[(f"{s.get('matricule')} — {s['prenom']} {s['nom']}", s["id"]) for s in students],
                required=True,
                list_height=4,
            )
            student_sel.pack(fill="x", pady=(0, 8))

        book_sel = SearchableSelector(
            dlg.body,
            "Livre souhaité (tapez pour filtrer)",
            options=[(f"[Dispo: {b['quantite_disponible']}] {b['titre']} — {b['auteur']}", b["id"]) for b in books],
            required=True,
            list_height=5,
        )
        book_sel.pack(fill="x", pady=(0, 8))

        notes_f = LabeledText(dlg.body, "Note / Motif (optionnel)", height=2)
        notes_f.pack(fill="x")

        def submit() -> None:
            dlg.clear_error()
            bid = book_sel.get_value()
            if bid is None:
                dlg.set_error("Veuillez sélectionner un livre.")
                return
            uid = int(student_sel.get_value()) if (student_sel and student_sel.get_value() is not None) else None  # type: ignore[arg-type]
            try:
                self.res_ctrl.create_reservation(livre_id=int(bid), utilisateur_id=uid, notes=notes_f.get())  # type: ignore[arg-type]
                dlg.destroy()
                self.notify("Réservation enregistrée.", "success")
                self.refresh()
                if self.on_data_changed:
                    self.on_data_changed()
            except (ValidationError, AuthorizationError, DatabaseError) as exc:
                dlg.set_error(str(exc))

        dlg.add_footer_buttons(submit_text="Réserver", on_submit=submit)

    def _validate_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        try:
            self.res_ctrl.validate_reservation(sel["_raw"]["id"])
            self.notify("Réservation validée (prête pour retrait).", "success")
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _convert_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        r = sel["_raw"]
        if not confirm_dialog(
            self,
            f"Convertir la réservation de « {r['livre_titre']} » ({r['etudiant_prenom']} {r['etudiant_nom']}) en emprunt actif ?",
            title="Convertir en location",
            danger=False,
        ):
            return
        try:
            self.res_ctrl.convert_to_loan(r["id"])
            self.notify("Réservation convertie en emprunt actif.", "success")
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _cancel_selected(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            return
        r = sel["_raw"]
        if not confirm_dialog(self, f"Annuler la réservation {format_code('RES', r['id'])} ?", danger=True):
            return
        try:
            self.res_ctrl.cancel_reservation(r["id"])
            self.notify("Réservation annulée.", "success")
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
