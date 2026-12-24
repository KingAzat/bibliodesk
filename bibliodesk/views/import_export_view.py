"""Centre complet d'Importation / Exportation, Modèles, PDF et Sauvegarde BiblioDesk."""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk
from typing import Callable, Optional

from components.data_table import DataTable
from components.dialogs import confirm_dialog
from config import COLORS, FONT_FAMILY
from controllers.admin_tools_controller import AdminToolsController
from database.connection import DatabaseError
from services.import_export_service import IMPORT_SCHEMAS
from utils.security import AuthorizationError
from utils.theme import make_button
from utils.validators import ValidationError


class ImportExportView(tk.Frame):
    """Hub AAA d'import de bibliothèques existantes, export Excel/CSV/JSON/PDF et sauvegardes."""

    def __init__(
        self,
        parent: tk.Misc,
        tools_controller: AdminToolsController,
        notify: Callable[[str, str], None],
        on_data_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.tools = tools_controller
        self.notify = notify
        self.on_data_changed = on_data_changed

        self._file_headers: list[str] = []
        self._raw_rows: list[dict[str, str]] = []
        self._mapping_vars: dict[str, tk.StringVar] = {}
        self._last_preview: Optional[dict] = None
        self._current_file_label = tk.StringVar(value="Aucun fichier sélectionné.")

        self._build_ui()

    def _build_ui(self) -> None:
        wrap = tk.Frame(self, bg=COLORS["bg"], padx=24, pady=16)
        wrap.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(wrap, style="Biblio.TNotebook")
        self.notebook.pack(fill="both", expand=True)

        self._tab_import = tk.Frame(self.notebook, bg=COLORS["white"], padx=20, pady=16)
        self._tab_export = tk.Frame(self.notebook, bg=COLORS["bg"], padx=8, pady=14)
        self._tab_backup = tk.Frame(self.notebook, bg=COLORS["bg"], padx=8, pady=14)

        self.notebook.add(self._tab_import, text="  Importer des données  ")
        self.notebook.add(self._tab_export, text="  Exporter & Rapports PDF  ")
        self.notebook.add(self._tab_backup, text="  Sauvegarde & Restauration  ")

        self._build_import_tab()
        self._build_export_tab()
        self._build_backup_tab()

    def refresh(self) -> None:
        pass

    # ==================================================================
    # ONGLET 1 : IMPORTATION INTELLIGENTE
    # ==================================================================
    def _build_import_tab(self) -> None:
        # Barre de configuration supérieure
        top = tk.Frame(self._tab_import, bg=COLORS["surface_alt"], padx=16, pady=12, highlightthickness=1, highlightbackground=COLORS["border"])
        top.pack(fill="x", pady=(0, 12))

        tk.Label(top, text="1. Type de données :", bg=COLORS["surface_alt"], fg=COLORS["navy"], font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 6))

        entity_opts = [(v["label"], k) for k, v in IMPORT_SCHEMAS.items()]
        self._entity_label_to_key = {lbl: k for lbl, k in entity_opts}
        self._entity_var = tk.StringVar(value=entity_opts[0][0])
        entity_cb = ttk.Combobox(top, textvariable=self._entity_var, values=[lbl for lbl, _ in entity_opts], state="readonly", width=24)
        entity_cb.pack(side="left", padx=(0, 14))
        entity_cb.bind("<<ComboboxSelected>>", lambda _e: self._rebuild_mapping_ui())

        tk.Label(top, text="Doublons :", bg=COLORS["surface_alt"], fg=COLORS["navy"], font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 6))
        self._mode_var = tk.StringVar(value="Ignorer les doublons")
        mode_cb = ttk.Combobox(
            top,
            textvariable=self._mode_var,
            values=["Ignorer les doublons", "Mettre à jour les existants"],
            state="readonly",
            width=24,
        )
        mode_cb.pack(side="left", padx=(0, 14))

        self._auto_cat_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            top,
            text="Créer les catégories manquantes",
            variable=self._auto_cat_var,
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9),
            activebackground=COLORS["surface_alt"],
        ).pack(side="left")

        # Sélection du fichier + Modèles
        file_bar = tk.Frame(self._tab_import, bg=COLORS["white"])
        file_bar.pack(fill="x", pady=(0, 10))

        make_button(
            file_bar,
            "Choisir un fichier (CSV, Excel, JSON)",
            self._pick_import_file,
            variant="info",
            icon_name="upload_white.png",
        ).pack(side="left", padx=(0, 8))

        make_button(
            file_bar,
            "Modèle Excel (.xlsx)",
            lambda: self._save_template("xlsx"),
            variant="outline",
            icon_name="download_navy.png",
        ).pack(side="left", padx=(0, 6))

        make_button(
            file_bar,
            "Modèle CSV",
            lambda: self._save_template("csv"),
            variant="outline",
            icon_name="download_navy.png",
        ).pack(side="left", padx=(0, 12))

        tk.Label(
            file_bar,
            textvariable=self._current_file_label,
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
        ).pack(side="left", fill="x", expand=True)

        # Zone 2 : Mapping des colonnes
        map_header = tk.Frame(self._tab_import, bg=COLORS["white"])
        map_header.pack(fill="x", pady=(4, 4))
        tk.Label(
            map_header,
            text="2. Correspondance des colonnes (auto-détectée, modifiable)",
            bg=COLORS["white"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side="left")

        self._mapping_frame = tk.Frame(
            self._tab_import,
            bg=COLORS["surface_alt"],
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        self._mapping_frame.pack(fill="x", pady=(0, 10))
        self._rebuild_mapping_ui()

        # Zone 3 : Boutons Valider / Importer + Compteurs
        exec_bar = tk.Frame(self._tab_import, bg=COLORS["white"])
        exec_bar.pack(fill="x", pady=(0, 8))

        self._btn_preview = make_button(
            exec_bar,
            "Prévisualiser & valider",
            self._run_preview,
            variant="primary",
            icon_name="refresh_navy.png",
            state="disabled",
        )
        self._btn_preview.pack(side="left", padx=(0, 8))

        self._btn_execute = make_button(
            exec_bar,
            "Lancer l'importation dans MySQL",
            self._run_execute,
            variant="sage",
            icon_name="check_white.png",
            state="disabled",
        )
        self._btn_execute.pack(side="left", padx=(0, 14))

        self._summary_var = tk.StringVar(value="Chargez un fichier puis cliquez sur « Prévisualiser & valider ».")
        tk.Label(
            exec_bar,
            textvariable=self._summary_var,
            bg=COLORS["white"],
            fg=COLORS["text_secondary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left")

        # Tableau de prévisualisation
        self._preview_table = DataTable(
            self._tab_import,
            columns=[
                {"key": "ligne", "label": "Ligne", "width": 65, "anchor": "center", "stretch": False},
                {"key": "resume", "label": "Données détectées", "width": 410, "anchor": "w"},
                {"key": "statut", "label": "Statut", "width": 135, "anchor": "center"},
                {"key": "detail", "label": "Détail / Anomalie", "width": 260, "anchor": "w"},
            ],
            page_size=10,
            empty_message="Aperçu des lignes importées (max. 60 lignes affichées ici).",
        )
        self._preview_table.pack(fill="both", expand=True)

    def _current_entity_key(self) -> str:
        return self._entity_label_to_key[self._entity_var.get()]

    def _current_mode_key(self) -> str:
        return "upsert" if "Mettre" in self._mode_var.get() else "skip"

    def _rebuild_mapping_ui(self) -> None:
        for w in self._mapping_frame.winfo_children():
            w.destroy()
        self._mapping_vars.clear()

        entity = self._current_entity_key()
        fields = IMPORT_SCHEMAS[entity]["fields"]
        auto_map = (
            self.tools.auto_map_columns(entity, self._file_headers)
            if self._file_headers
            else {}
        )
        choices = ["(Ignorer)"] + self._file_headers

        for idx, field in enumerate(fields):
            r, c = divmod(idx, 4)
            self._mapping_frame.columnconfigure(c, weight=1, uniform="mapcol")
            cell = tk.Frame(self._mapping_frame, bg=COLORS["surface_alt"], padx=6, pady=4)
            cell.grid(row=r, column=c, sticky="ew")

            lbl_text = f"{field['label']} *" if field["required"] else field["label"]
            tk.Label(
                cell,
                text=lbl_text,
                bg=COLORS["surface_alt"],
                fg=COLORS["navy"] if field["required"] else COLORS["text_secondary"],
                font=(FONT_FAMILY, 8, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 2))

            default_val = auto_map.get(field["key"]) or "(Ignorer)"
            var = tk.StringVar(value=default_val)
            cb = ttk.Combobox(cell, textvariable=var, values=choices, state="readonly", font=(FONT_FAMILY, 8))
            cb.pack(fill="x")
            self._mapping_vars[field["key"]] = var

    def _collect_mapping(self) -> dict[str, Optional[str]]:
        return {
            key: (None if var.get() == "(Ignorer)" else var.get())
            for key, var in self._mapping_vars.items()
        }

    def _pick_import_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Importer des données existantes",
            filetypes=[
                ("Fichiers tabulaires", "*.csv *.xlsx *.xlsm *.json"),
                ("Excel", "*.xlsx *.xlsm"),
                ("CSV", "*.csv"),
                ("JSON", "*.json"),
            ],
        )
        if not path:
            return
        try:
            headers, rows = self.tools.read_tabular_file(path)
        except ValidationError as exc:
            self.notify(str(exc), "error")
            return

        self._file_headers = headers
        self._raw_rows = rows
        self._last_preview = None
        short_name = path.replace("\\", "/").split("/")[-1]
        self._current_file_label.configure(fg=COLORS["navy"])
        self._current_file_label.set(f"{short_name} — {len(rows)} ligne(s), {len(headers)} colonne(s)")
        self._rebuild_mapping_ui()
        self._btn_preview.configure(state="normal")
        self._btn_execute.configure(state="disabled")
        self._run_preview()

    def _run_preview(self) -> None:
        if not self._raw_rows:
            return
        try:
            preview = self.tools.preview_import(
                entity=self._current_entity_key(),
                raw_rows=self._raw_rows,
                mapping=self._collect_mapping(),
                mode=self._current_mode_key(),
            )
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
            return

        self._last_preview = preview
        cnt = preview["counts"]
        self._summary_var.set(
            f"Total : {preview['total']}  •  Nouveaux : {cnt['new']}  •  "
            f"Mises à jour : {cnt['update']}  •  Ignorés : {cnt['skip']}  •  Erreurs : {cnt['error']}"
        )

        rows = []
        for r in preview["preview_rows"]:
            st = r["statut"]
            tag = (
                "badge_ok"
                if st == "Nouveau"
                else ("badge_info" if st == "Mise à jour" else ("badge_danger" if st == "Erreur" else "badge_muted"))
            )
            rows.append({**r, "_tag": tag})
        self._preview_table.set_data(rows)
        can_run = (cnt["new"] + cnt["update"]) > 0
        self._btn_execute.configure(state="normal" if can_run else "disabled")

    def _run_execute(self) -> None:
        if not self._raw_rows or not self._last_preview:
            return
        cnt = self._last_preview["counts"]
        if not confirm_dialog(
            self,
            f"Importer {cnt['new']} nouveau(x) élément(s) et mettre à jour {cnt['update']} "
            f"élément(s) dans « {self._entity_var.get()} » ?",
            title="Confirmer l'importation",
            danger=False,
        ):
            return
        try:
            res = self.tools.execute_import(
                entity=self._current_entity_key(),
                raw_rows=self._raw_rows,
                mapping=self._collect_mapping(),
                mode=self._current_mode_key(),
                auto_create_categories=self._auto_cat_var.get(),
            )
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")
            return

        msg = (
            f"Import terminé : {res['created']} créé(s), {res['updated']} mis à jour, "
            f"{res['skipped']} ignoré(s), {len(res['errors'])} erreur(s)."
        )
        self._summary_var.set(msg)
        self._btn_execute.configure(state="disabled")
        self.notify(msg, "success" if not res["errors"] else "warning")
        if self.on_data_changed:
            self.on_data_changed()

    def _save_template(self, fmt: str) -> None:
        entity = self._current_entity_key()
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Enregistrer le modèle d'import",
            initialfile=f"modele_{entity}.{fmt}",
            defaultextension=f".{fmt}",
            filetypes=[(fmt.upper(), f"*.{fmt}")],
        )
        if not path:
            return
        try:
            self.tools.generate_template(entity, path)
            self.notify(f"Modèle « {entity} » enregistré avec succès.", "success")
        except Exception as exc:
            self.notify(str(exc), "error")

    # ==================================================================
    # ONGLET 2 : EXPORTS EXCEL / CSV / JSON & RAPPORTS PDF
    # ==================================================================
    def _build_export_tab(self) -> None:
        tk.Label(
            self._tab_export,
            text="Exports de données (Excel, CSV, JSON)",
            bg=COLORS["bg"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(fill="x", padx=6, pady=(2, 8))

        grid = tk.Frame(self._tab_export, bg=COLORS["bg"])
        grid.pack(fill="x", pady=(0, 18))
        for i in range(3):
            grid.columnconfigure(i, weight=1, uniform="exp")

        datasets = [
            ("livres", "Catalogue des livres", "ISBN, titres, auteurs, catégories et stocks en temps réel."),
            ("etudiants", "Liste des étudiants", "Matricules, coordonnées, statuts et dates d'inscription."),
            ("categories", "Catégories", "Ensemble des rayons et nombre d'ouvrages associés."),
            ("locations", "Historique des locations", "Tous les emprunts, dates prévues/effectives et statuts."),
            ("retards", "Emprunts en retard", "Extraction ciblée des ouvrages non restitués à échéance."),
            ("reservations", "Réservations", "Demandes actives, validées, expirées et converties."),
        ]
        for idx, (key, title, desc) in enumerate(datasets):
            r, c = divmod(idx, 3)
            card = tk.Frame(
                grid,
                bg=COLORS["white"],
                highlightthickness=1,
                highlightbackground=COLORS["border"],
                padx=16,
                pady=14,
            )
            card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
            tk.Frame(card, bg=COLORS["navy"], height=3).pack(fill="x", pady=(0, 10))
            tk.Label(card, text=title, bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(card, text=desc, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 8), wraplength=260, justify="left", anchor="w").pack(fill="x", pady=(4, 12))
            btns = tk.Frame(card, bg=COLORS["white"])
            btns.pack(fill="x")
            make_button(btns, "Excel", lambda k=key: self._export_file(k, "xlsx"), variant="sage", padx=10, pady=4, font_size=8).pack(side="left", padx=(0, 6))
            make_button(btns, "CSV", lambda k=key: self._export_file(k, "csv"), variant="info", padx=10, pady=4, font_size=8).pack(side="left", padx=(0, 6))
            make_button(btns, "JSON", lambda k=key: self._export_file(k, "json"), variant="ghost", padx=10, pady=4, font_size=8).pack(side="left")

        tk.Label(
            self._tab_export,
            text="Documents & Rapports PDF officiels",
            bg=COLORS["bg"],
            fg=COLORS["navy"],
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(fill="x", padx=6, pady=(4, 8))

        pdf_row = tk.Frame(self._tab_export, bg=COLORS["bg"])
        pdf_row.pack(fill="x")
        for i in range(3):
            pdf_row.columnconfigure(i, weight=1, uniform="pdf")

        pdfs = [
            ("Rapport statistique complet", "KPIs, graphique 12 mois, répartition et top des livres empruntés.", COLORS["gold"], lambda: self._export_pdf("report")),
            ("Catalogue imprimable", "Liste complète du fonds documentaire classée par catégorie.", COLORS["navy"], lambda: self._export_pdf("catalog")),
            ("Avis de relance des retards", "Lettres individuelles prêtes à remettre aux étudiants en retard.", COLORS["red"], lambda: self._export_pdf("overdue")),
        ]
        for idx, (title, desc, bar_col, cb) in enumerate(pdfs):
            card = tk.Frame(pdf_row, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=16, pady=14)
            card.grid(row=0, column=idx, sticky="nsew", padx=6, pady=4)
            tk.Frame(card, bg=bar_col, height=3).pack(fill="x", pady=(0, 10))
            tk.Label(card, text=title, bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(card, text=desc, bg=COLORS["white"], fg=COLORS["text_muted"], font=(FONT_FAMILY, 8), wraplength=260, justify="left", anchor="w").pack(fill="x", pady=(4, 12))
            make_button(card, "Générer le PDF", cb, variant="primary", icon_name="pdf_white.png", padx=12, pady=5, font_size=9).pack(anchor="w")

    def _export_file(self, dataset: str, fmt: str) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self,
            title=f"Exporter {dataset}",
            initialfile=f"bibliodesk_{dataset}_{stamp}.{fmt}",
            defaultextension=f".{fmt}",
            filetypes=[(fmt.upper(), f"*.{fmt}")],
        )
        if not path:
            return
        try:
            count = self.tools.export_dataset(dataset, path)
            self.notify(f"Export réussi : {count} ligne(s) enregistrée(s).", "success")
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    def _export_pdf(self, kind: str) -> None:
        stamp = date.today().strftime("%Y%m%d")
        names = {
            "report": f"rapport_bibliodesk_{stamp}.pdf",
            "catalog": f"catalogue_bibliodesk_{stamp}.pdf",
            "overdue": f"relances_retards_{stamp}.pdf",
        }
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Enregistrer le document PDF",
            initialfile=names[kind],
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            if kind == "report":
                self.tools.generate_library_report_pdf(path, months=12)
            elif kind == "catalog":
                self.tools.generate_catalog_pdf(path)
            else:
                self.tools.generate_overdue_notice_pdf(path)
            self.notify("Document PDF généré avec succès.", "success")
        except (ValidationError, AuthorizationError, DatabaseError) as exc:
            self.notify(str(exc), "error")

    # ==================================================================
    # ONGLET 3 : SAUVEGARDE & RESTAURATION COMPLÈTE
    # ==================================================================
    def _build_backup_tab(self) -> None:
        grid = tk.Frame(self._tab_backup, bg=COLORS["bg"])
        grid.pack(fill="x", padx=6, pady=8)
        grid.columnconfigure(0, weight=1, uniform="bk")
        grid.columnconfigure(1, weight=1, uniform="bk")

        # Carte Sauvegarde
        bk_card = tk.Frame(grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=24, pady=22)
        bk_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Frame(bk_card, bg=COLORS["sage"], height=4).pack(fill="x", pady=(0, 14))
        tk.Label(bk_card, text="Sauvegarde complète de la bibliothèque", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(
            bk_card,
            text=(
                "Exporte l'ensemble de votre catalogue (catégories, livres), les fiches étudiants "
                "(sans mots de passe en clair), l'historique des locations et vos paramètres dans une "
                "archive JSON structurée, idéale avant une mise à jour ou pour archiver une année académique."
            ),
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 18))
        make_button(bk_card, "Créer une sauvegarde (.json)", self._run_backup, variant="sage", icon_name="download_white.png", pady=8).pack(anchor="w")

        # Carte Restauration
        rs_card = tk.Frame(grid, bg=COLORS["white"], highlightthickness=1, highlightbackground=COLORS["border"], padx=24, pady=22)
        rs_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        tk.Frame(rs_card, bg=COLORS["gold"], height=4).pack(fill="x", pady=(0, 14))
        tk.Label(rs_card, text="Restaurer / Fusionner une sauvegarde", bg=COLORS["white"], fg=COLORS["navy"], font=(FONT_FAMILY, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(
            rs_card,
            text=(
                "Importe une archive JSON BiblioDesk existante dans la base MySQL courante. "
                "Les doublons sont ignorés automatiquement afin de préserver les données existantes "
                "ainsi que vos comptes administrateurs."
            ),
            bg=COLORS["white"],
            fg=COLORS["text_muted"],
            font=(FONT_FAMILY, 9),
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 18))
        make_button(rs_card, "Restaurer une sauvegarde (.json)", self._run_restore, variant="gold", icon_name="upload_white.png", pady=8).pack(anchor="w")

    def _run_backup(self) -> None:
        stamp = date.today().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Enregistrer la sauvegarde complète",
            initialfile=f"bibliodesk_backup_{stamp}.json",
            defaultextension=".json",
            filetypes=[("Archive JSON", "*.json")],
        )
        if not path:
            return
        try:
            counts = self.tools.export_full_backup(path)
            self.notify(
                f"Sauvegarde créée ({counts['livres']} livres, {counts['etudiants']} étudiants, {counts['locations']} locations).",
                "success",
            )
        except Exception as exc:
            self.notify(str(exc), "error")

    def _run_restore(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Choisir une sauvegarde BiblioDesk (.json)",
            filetypes=[("Archive JSON", "*.json")],
        )
        if not path:
            return
        if not confirm_dialog(
            self,
            "Fusionner cette archive de sauvegarde avec la base de données actuelle ?",
            title="Confirmation de restauration",
            danger=False,
        ):
            return
        try:
            added = self.tools.restore_full_backup(path)
            self.notify(
                f"Restauration terminée : +{added['categories']} cat., +{added['livres']} livres, +{added['etudiants']} étudiants.",
                "success",
            )
            if self.on_data_changed:
                self.on_data_changed()
        except Exception as exc:
            self.notify(str(exc), "error")
