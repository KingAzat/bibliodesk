"""Service d'importation / exportation multi-formats (CSV, Excel XLSX, JSON) et sauvegarde complète."""

from __future__ import annotations

import csv
import json
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from config import APP_VERSION
from database.connection import DatabaseManager
from services.audit_service import AuditService
from services.settings_service import SettingsService
from utils.security import hash_password, require_admin
from utils.validators import (
    ValidationError,
    parse_date,
    parse_optional_year,
    parse_positive_int,
    validate_email,
    validate_isbn,
    validate_matricule,
    validate_phone,
)

# Champs cibles et synonymes FR/EN pour l'auto-mapping intelligent
IMPORT_SCHEMAS: dict[str, dict[str, Any]] = {
    "livres": {
        "label": "Catalogue des livres",
        "fields": [
            {"key": "titre", "label": "Titre", "required": True, "synonyms": ["titre", "title", "nom", "ouvrage", "book", "livre"]},
            {"key": "auteur", "label": "Auteur", "required": True, "synonyms": ["auteur", "author", "ecrivain", "writer"]},
            {"key": "categorie", "label": "Catégorie", "required": True, "synonyms": ["categorie", "category", "genre", "theme", "rayon", "discipline"]},
            {"key": "isbn", "label": "ISBN", "required": False, "synonyms": ["isbn", "isbn13", "isbn10", "code_isbn", "code"]},
            {"key": "editeur", "label": "Éditeur", "required": False, "synonyms": ["editeur", "publisher", "maison_edition", "edition"]},
            {"key": "annee_publication", "label": "Année", "required": False, "synonyms": ["annee_publication", "annee", "year", "date_publication", "pub_year"]},
            {"key": "quantite_totale", "label": "Quantité totale", "required": False, "synonyms": ["quantite_totale", "quantite", "qty", "quantity", "stock", "exemplaires", "total", "nb_exemplaires"]},
            {"key": "description", "label": "Description", "required": False, "synonyms": ["description", "resume", "summary", "notes", "synopsis"]},
        ],
    },
    "etudiants": {
        "label": "Étudiants / Lecteurs",
        "fields": [
            {"key": "nom", "label": "Nom", "required": True, "synonyms": ["nom", "last_name", "lastname", "surname", "famille"]},
            {"key": "prenom", "label": "Prénom", "required": True, "synonyms": ["prenom", "first_name", "firstname", "given_name"]},
            {"key": "matricule", "label": "Matricule", "required": True, "synonyms": ["matricule", "id_etudiant", "student_id", "code", "numero", "num_carte"]},
            {"key": "email", "label": "Email", "required": True, "synonyms": ["email", "mail", "courriel", "adresse_email", "e_mail"]},
            {"key": "telephone", "label": "Téléphone", "required": False, "synonyms": ["telephone", "tel", "phone", "mobile", "contact"]},
            {"key": "statut", "label": "Statut", "required": False, "synonyms": ["statut", "status", "etat", "state", "actif"]},
            {"key": "mot_de_passe", "label": "Mot de passe", "required": False, "synonyms": ["mot_de_passe", "password", "mdp", "pass"]},
        ],
    },
    "categories": {
        "label": "Catégories de livres",
        "fields": [
            {"key": "nom", "label": "Nom de la catégorie", "required": True, "synonyms": ["nom", "name", "categorie", "category", "libelle", "titre"]},
            {"key": "description", "label": "Description", "required": False, "synonyms": ["description", "desc", "details", "notes"]},
        ],
    },
    "locations": {
        "label": "Historique des locations",
        "fields": [
            {"key": "matricule_ou_email", "label": "Étudiant (Matricule ou Email)", "required": True, "synonyms": ["matricule_ou_email", "matricule", "email", "etudiant", "student", "student_id", "emprunteur"]},
            {"key": "isbn_ou_titre", "label": "Livre (ISBN ou Titre)", "required": True, "synonyms": ["isbn_ou_titre", "isbn", "titre", "livre", "book", "title"]},
            {"key": "date_emprunt", "label": "Date d'emprunt", "required": False, "synonyms": ["date_emprunt", "borrow_date", "debut", "date_sortie", "emprunt"]},
            {"key": "date_retour_prevue", "label": "Retour prévu", "required": False, "synonyms": ["date_retour_prevue", "retour_prevu", "due_date", "echeance", "date_echeance"]},
            {"key": "date_retour_effective", "label": "Retour effectif", "required": False, "synonyms": ["date_retour_effective", "retour_effectif", "return_date", "date_retour"]},
            {"key": "statut", "label": "Statut", "required": False, "synonyms": ["statut", "status", "etat"]},
        ],
    },
}

TEMPLATE_SAMPLES: dict[str, tuple[list[str], list[list[Any]]]] = {
    "livres": (
        ["isbn", "titre", "auteur", "categorie", "editeur", "annee_publication", "quantite_totale", "description"],
        [
            ["978-2212679999", "Structures de Données en Python", "Michel Divay", "Informatique", "Dunod", 2023, 6, "Algorithmes et structures de données appliqués."],
            ["978-2070413119", "Le Comte de Monte-Cristo", "Alexandre Dumas", "Littérature", "Gallimard", 1844, 4, "Roman d'aventure classique."],
        ],
    ),
    "etudiants": (
        ["matricule", "nom", "prenom", "email", "telephone", "statut"],
        [
            ["ETU101", "Ouédraogo", "Fanta", "fanta.ouedraogo@etu.bf", "+226 70 44 55 66", "actif"],
            ["ETU102", "Kaboré", "Souleymane", "souleymane.kabore@etu.bf", "+226 76 33 22 11", "actif"],
        ],
    ),
    "categories": (
        ["nom", "description"],
        [
            ["Droit", "Droit civil, droit pénal, droit constitutionnel et administratif."],
            ["Médecine", "Anatomie, pharmacologie et sciences médicales."],
        ],
    ),
    "locations": (
        ["matricule_ou_email", "isbn_ou_titre", "date_emprunt", "date_retour_prevue", "date_retour_effective", "statut"],
        [
            ["ETU001", "Clean Code", "10/11/2026", "24/11/2026", "22/11/2026", "retourne"],
            ["ETU002", "Python pour tous", "18/12/2026", "01/01/2027", "", "en_cours"],
        ],
    ),
}


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.strip().lower().replace(" ", "_").replace("-", "_").replace("'", "_")


def _json_default(obj: Any) -> str:
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


class ImportExportService:
    """Importation avec mapping/prévisualisation, export multi-format et sauvegarde complète."""

    # ------------------------------------------------------------------
    # Lecture de fichiers (CSV, XLSX, JSON)
    # ------------------------------------------------------------------
    @staticmethod
    def read_tabular_file(file_path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
        """Lit un fichier CSV, XLSX ou JSON et retourne `(en-têtes, lignes_dict)`."""
        path = Path(file_path)
        if not path.exists():
            raise ValidationError("Le fichier sélectionné est introuvable.")
        ext = path.suffix.lower()

        if ext == ".csv":
            raw_bytes = path.read_bytes()
            text = None
            for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
                try:
                    text = raw_bytes.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if text is None:
                raise ValidationError("Encodage CSV non reconnu.")
            sample = text[:4096]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
                delimiter = dialect.delimiter
            except csv.Error:
                delimiter = ";" if sample.count(";") >= sample.count(",") else ","

            reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
            if not reader.fieldnames:
                raise ValidationError("Le fichier CSV ne contient aucun en-tête.")
            headers = [h.strip() for h in reader.fieldnames if h and h.strip()]
            rows: list[dict[str, str]] = []
            for row in reader:
                cleaned = {h: (str(row.get(h) or "").strip()) for h in headers}
                if any(cleaned.values()):
                    rows.append(cleaned)
            return headers, rows

        if ext in {".xlsx", ".xlsm"}:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            ws = wb.active
            iter_rows = ws.iter_rows(values_only=True)
            try:
                raw_headers = next(iter_rows)
            except StopIteration as exc:
                wb.close()
                raise ValidationError("La feuille Excel est vide.") from exc

            headers = [
                str(h).strip() if h is not None and str(h).strip() else f"Colonne_{i + 1}"
                for i, h in enumerate(raw_headers)
            ]
            rows = []
            for vals in iter_rows:
                row_dict: dict[str, str] = {}
                for i, h in enumerate(headers):
                    v = vals[i] if i < len(vals) else ""
                    if isinstance(v, datetime):
                        row_dict[h] = v.strftime("%Y-%m-%d")
                    elif isinstance(v, date):
                        row_dict[h] = v.strftime("%Y-%m-%d")
                    elif isinstance(v, float) and v.is_integer():
                        row_dict[h] = str(int(v))
                    else:
                        row_dict[h] = "" if v is None else str(v).strip()
                if any(row_dict.values()):
                    rows.append(row_dict)
            wb.close()
            return headers, rows

        if ext == ".json":
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValidationError(f"Fichier JSON invalide : {exc}") from exc
            if isinstance(data, dict):
                # Supporte soit un objet contenant une clé liste, soit une sauvegarde BiblioDesk
                for k in ("rows", "data", "items", "livres", "etudiants", "categories", "locations"):
                    if isinstance(data.get(k), list):
                        data = data[k]
                        break
            if not isinstance(data, list) or not data:
                raise ValidationError("Le JSON doit contenir une liste non vide d'objets.")
            headers_set: list[str] = []
            rows = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                for k in item.keys():
                    if k not in headers_set:
                        headers_set.append(str(k))
                rows.append({str(k): "" if v is None else str(v).strip() for k, v in item.items()})
            return headers_set, rows

        raise ValidationError("Format non supporté. Utilisez un fichier CSV, Excel (.xlsx) ou JSON.")

    @staticmethod
    def auto_map_columns(entity: str, file_headers: list[str]) -> dict[str, Optional[str]]:
        """Associe automatiquement les colonnes du fichier aux champs BiblioDesk."""
        schema = IMPORT_SCHEMAS.get(entity)
        if not schema:
            raise ValidationError(f"Type d'import inconnu : {entity}")

        norm_headers = {_norm(h): h for h in file_headers}
        mapping: dict[str, Optional[str]] = {}
        used: set[str] = set()

        for field in schema["fields"]:
            matched: Optional[str] = None
            for syn in field["synonyms"]:
                key = _norm(syn)
                if key in norm_headers and norm_headers[key] not in used:
                    matched = norm_headers[key]
                    break
            if matched is None:
                # Correspondance partielle secondaire
                for syn in field["synonyms"]:
                    key = _norm(syn)
                    for nh, orig in norm_headers.items():
                        if orig not in used and key in nh:
                            matched = orig
                            break
                    if matched:
                        break
            mapping[field["key"]] = matched
            if matched:
                used.add(matched)
        return mapping

    # ------------------------------------------------------------------
    # Normalisation & prévisualisation
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_row(raw_row: dict[str, str], mapping: dict[str, Optional[str]]) -> dict[str, str]:
        out: dict[str, str] = {}
        for target_key, source_col in mapping.items():
            out[target_key] = raw_row.get(source_col, "").strip() if source_col else ""
        return out

    @classmethod
    def preview_import(
        cls,
        current_user: dict,
        entity: str,
        raw_rows: list[dict[str, str]],
        mapping: dict[str, Optional[str]],
        mode: str = "skip",
    ) -> dict[str, Any]:
        """Valide les lignes sans modifier la base et prépare un aperçu lisible."""
        require_admin(current_user)
        if entity not in IMPORT_SCHEMAS:
            raise ValidationError("Type d'import invalide.")

        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute("SELECT id, UPPER(isbn) AS isbn, LOWER(titre) AS titre FROM livres")
            existing_books = cursor.fetchall()
            book_by_isbn = {r["isbn"]: r["id"] for r in existing_books if r["isbn"]}
            book_by_title = {r["titre"]: r["id"] for r in existing_books}

            cursor.execute("SELECT id, LOWER(email) AS email, UPPER(matricule) AS mat FROM utilisateurs")
            existing_users = cursor.fetchall()
            user_by_email = {r["email"]: r["id"] for r in existing_users}
            user_by_mat = {r["mat"]: r["id"] for r in existing_users if r["mat"]}

            cursor.execute("SELECT id, LOWER(nom) AS nom FROM categories")
            cat_by_name = {r["nom"]: r["id"] for r in cursor.fetchall()}

        preview_rows: list[dict[str, Any]] = []
        counts = {"new": 0, "update": 0, "skip": 0, "error": 0}
        errors: list[str] = []

        for idx, raw in enumerate(raw_rows, start=2):
            data = cls._extract_row(raw, mapping)
            status = "Nouveau"
            detail = ""
            try:
                if entity == "livres":
                    titre = data.get("titre", "")
                    auteur = data.get("auteur", "")
                    cat = data.get("categorie", "")
                    if not titre or not auteur or not cat:
                        raise ValidationError("Titre, auteur et catégorie requis.")
                    isbn = validate_isbn(data.get("isbn") or None)
                    parse_optional_year(data.get("annee_publication") or None)
                    if data.get("quantite_totale"):
                        parse_positive_int(data["quantite_totale"], "Quantité", min_val=1)
                    exists = (isbn and isbn.upper() in book_by_isbn) or (titre.lower() in book_by_title)
                    if exists:
                        status = "Mise à jour" if mode == "upsert" else "Ignoré (doublon)"
                        counts["update" if mode == "upsert" else "skip"] += 1
                    else:
                        counts["new"] += 1
                    if cat.lower() not in cat_by_name:
                        detail = f"Catégorie « {cat} » à créer"
                    summary = f"{titre} — {auteur} ({cat})"

                elif entity == "etudiants":
                    nom = data.get("nom", "")
                    prenom = data.get("prenom", "")
                    if not nom or not prenom:
                        raise ValidationError("Nom et prénom requis.")
                    mat = validate_matricule(data.get("matricule", ""))
                    email = validate_email(data.get("email", ""))
                    validate_phone(data.get("telephone") or None, required=False)
                    exists = (email.lower() in user_by_email) or (mat.upper() in user_by_mat)
                    if exists:
                        status = "Mise à jour" if mode == "upsert" else "Ignoré (doublon)"
                        counts["update" if mode == "upsert" else "skip"] += 1
                    else:
                        counts["new"] += 1
                    summary = f"{mat} — {prenom} {nom} ({email})"

                elif entity == "categories":
                    nom = data.get("nom", "")
                    if not nom:
                        raise ValidationError("Nom de catégorie requis.")
                    if nom.lower() in cat_by_name:
                        status = "Mise à jour" if mode == "upsert" else "Ignoré (doublon)"
                        counts["update" if mode == "upsert" else "skip"] += 1
                    else:
                        counts["new"] += 1
                    summary = f"{nom}"

                else:  # locations
                    stud_key = data.get("matricule_ou_email", "")
                    book_key = data.get("isbn_ou_titre", "")
                    if not stud_key or not book_key:
                        raise ValidationError("Identifiant étudiant et livre requis.")
                    uid = user_by_mat.get(stud_key.upper()) or user_by_email.get(stud_key.lower())
                    if not uid:
                        raise ValidationError(f"Étudiant introuvable : {stud_key}")
                    bid = book_by_isbn.get(book_key.upper()) or book_by_title.get(book_key.lower())
                    if not bid:
                        raise ValidationError(f"Livre introuvable : {book_key}")
                    d_emp = parse_date(data["date_emprunt"], "Date emprunt") if data.get("date_emprunt") else date.today()
                    d_prev = parse_date(data["date_retour_prevue"], "Retour prévu") if data.get("date_retour_prevue") else d_emp + timedelta(days=14)
                    if d_prev < d_emp:
                        raise ValidationError("Date de retour prévue antérieure à la date d'emprunt.")
                    if data.get("date_retour_effective"):
                        d_eff = parse_date(data["date_retour_effective"], "Retour effectif")
                        if d_eff < d_emp:
                            raise ValidationError("Date de retour effective invalide.")
                    counts["new"] += 1
                    summary = f"{stud_key} -> {book_key} ({d_emp.strftime('%d/%m/%Y')})"
            except ValidationError as exc:
                status = "Erreur"
                detail = str(exc)
                summary = " | ".join(v for v in data.values() if v)[:65]
                counts["error"] += 1
                errors.append(f"Ligne {idx} : {exc}")

            if len(preview_rows) < 60:
                preview_rows.append(
                    {"ligne": idx, "resume": summary, "statut": status, "detail": detail}
                )

        return {
            "total": len(raw_rows),
            "counts": counts,
            "preview_rows": preview_rows,
            "errors": errors,
        }

    # ------------------------------------------------------------------
    # Exécution de l'importation en base MySQL
    # ------------------------------------------------------------------
    @classmethod
    def execute_import(
        cls,
        current_user: dict,
        entity: str,
        raw_rows: list[dict[str, str]],
        mapping: dict[str, Optional[str]],
        mode: str = "skip",
        auto_create_categories: bool = True,
        default_student_password: str = "Etudiant@2026",
    ) -> dict[str, Any]:
        """Importe réellement les données dans MySQL en maintenant l'intégrité des stocks."""
        actor = require_admin(current_user)
        if entity not in IMPORT_SCHEMAS:
            raise ValidationError("Type d'import invalide.")

        created = 0
        updated = 0
        skipped = 0
        errors: list[str] = []
        default_pwd_hash = hash_password(default_student_password) if entity == "etudiants" else ""
        default_loan_days = SettingsService.get_int("duree_emprunt_jours", 14)

        with DatabaseManager.transaction() as (_, cursor):
            # Caches internes pour accélérer l'import massif
            cursor.execute("SELECT id, LOWER(nom) AS nom FROM categories")
            cat_cache = {r["nom"]: r["id"] for r in cursor.fetchall()}

            cursor.execute("SELECT id, UPPER(isbn) AS isbn, LOWER(titre) AS titre FROM livres")
            book_rows = cursor.fetchall()
            book_by_isbn = {r["isbn"]: r["id"] for r in book_rows if r["isbn"]}
            book_by_title = {r["titre"]: r["id"] for r in book_rows}

            cursor.execute("SELECT id, LOWER(email) AS email, UPPER(matricule) AS mat FROM utilisateurs")
            u_rows = cursor.fetchall()
            user_by_email = {r["email"]: r["id"] for r in u_rows}
            user_by_mat = {r["mat"]: r["id"] for r in u_rows if r["mat"]}

            for idx, raw in enumerate(raw_rows, start=2):
                data = cls._extract_row(raw, mapping)
                try:
                    if entity == "categories":
                        nom = (data.get("nom") or "").strip()
                        if not nom:
                            raise ValidationError("Nom obligatoire.")
                        desc = (data.get("description") or "").strip() or None
                        existing_id = cat_cache.get(nom.lower())
                        if existing_id:
                            if mode == "upsert":
                                cursor.execute(
                                    "UPDATE categories SET nom = %s, description = COALESCE(%s, description) WHERE id = %s",
                                    (nom, desc, existing_id),
                                )
                                updated += 1
                            else:
                                skipped += 1
                        else:
                            cursor.execute(
                                "INSERT INTO categories (nom, description) VALUES (%s, %s)",
                                (nom, desc),
                            )
                            cat_cache[nom.lower()] = cursor.lastrowid
                            created += 1

                    elif entity == "livres":
                        titre = (data.get("titre") or "").strip()
                        auteur = (data.get("auteur") or "").strip()
                        cat_name = (data.get("categorie") or "").strip()
                        if not titre or not auteur or not cat_name:
                            raise ValidationError("Titre, auteur et catégorie requis.")
                        isbn = validate_isbn(data.get("isbn") or None)
                        editeur = (data.get("editeur") or "").strip() or None
                        annee = parse_optional_year(data.get("annee_publication") or None)
                        qte = (
                            parse_positive_int(data["quantite_totale"], "Quantité", min_val=1)
                            if data.get("quantite_totale")
                            else 1
                        )
                        desc = (data.get("description") or "").strip() or None

                        cat_id = cat_cache.get(cat_name.lower())
                        if not cat_id:
                            if auto_create_categories:
                                cursor.execute(
                                    "INSERT INTO categories (nom, description) VALUES (%s, %s)",
                                    (cat_name, "Catégorie créée automatiquement lors de l'import."),
                                )
                                cat_id = cursor.lastrowid
                                cat_cache[cat_name.lower()] = cat_id
                            else:
                                raise ValidationError(f"Catégorie inexistante : {cat_name}")

                        existing_id = (book_by_isbn.get(isbn.upper()) if isbn else None) or book_by_title.get(titre.lower())
                        if existing_id:
                            if mode == "upsert":
                                cursor.execute(
                                    "SELECT COUNT(*) AS act FROM locations WHERE livre_id = %s AND statut IN ('en_cours', 'en_retard')",
                                    (existing_id,),
                                )
                                act = cursor.fetchone()["act"]
                                safe_qte = max(qte, act)
                                cursor.execute(
                                    """
                                    UPDATE livres
                                    SET isbn = COALESCE(%s, isbn), titre = %s, auteur = %s,
                                        editeur = COALESCE(%s, editeur), categorie_id = %s,
                                        annee_publication = COALESCE(%s, annee_publication),
                                        description = COALESCE(%s, description),
                                        quantite_totale = %s, quantite_disponible = %s
                                    WHERE id = %s
                                    """,
                                    (isbn, titre, auteur, editeur, cat_id, annee, desc, safe_qte, safe_qte - act, existing_id),
                                )
                                updated += 1
                            else:
                                skipped += 1
                        else:
                            cursor.execute(
                                """
                                INSERT INTO livres
                                    (isbn, titre, auteur, editeur, categorie_id, annee_publication,
                                     description, quantite_totale, quantite_disponible)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                                """,
                                (isbn, titre, auteur, editeur, cat_id, annee, desc, qte, qte),
                            )
                            new_id = cursor.lastrowid
                            if isbn:
                                book_by_isbn[isbn.upper()] = new_id
                            book_by_title[titre.lower()] = new_id
                            created += 1

                    elif entity == "etudiants":
                        nom = (data.get("nom") or "").strip()
                        prenom = (data.get("prenom") or "").strip()
                        if not nom or not prenom:
                            raise ValidationError("Nom et prénom requis.")
                        mat = validate_matricule(data.get("matricule", ""))
                        email = validate_email(data.get("email", ""))
                        tel = validate_phone(data.get("telephone") or None, required=False)
                        raw_statut = _norm(data.get("statut", "actif"))
                        statut = "inactif" if raw_statut in {"inactif", "inactive", "0", "non"} else "actif"
                        pwd_val = (data.get("mot_de_passe") or "").strip()
                        pwd_h = hash_password(pwd_val) if len(pwd_val) >= 6 else default_pwd_hash

                        existing_id = user_by_mat.get(mat.upper()) or user_by_email.get(email.lower())
                        if existing_id:
                            if mode == "upsert":
                                cursor.execute(
                                    """
                                    UPDATE utilisateurs
                                    SET nom = %s, prenom = %s, telephone = COALESCE(%s, telephone),
                                        statut = %s
                                    WHERE id = %s AND role = 'etudiant'
                                    """,
                                    (nom, prenom, tel, statut, existing_id),
                                )
                                updated += 1
                            else:
                                skipped += 1
                        else:
                            cursor.execute(
                                """
                                INSERT INTO utilisateurs
                                    (nom, prenom, identifiant, email, matricule, telephone, mot_de_passe, role, statut)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, 'etudiant', %s)
                                """,
                                (nom, prenom, mat.lower(), email, mat, tel, pwd_h, statut),
                            )
                            new_id = cursor.lastrowid
                            user_by_mat[mat.upper()] = new_id
                            user_by_email[email.lower()] = new_id
                            created += 1

                    else:  # locations
                        stud_key = (data.get("matricule_ou_email") or "").strip()
                        book_key = (data.get("isbn_ou_titre") or "").strip()
                        uid = user_by_mat.get(stud_key.upper()) or user_by_email.get(stud_key.lower())
                        if not uid:
                            raise ValidationError(f"Étudiant introuvable : {stud_key}")
                        bid = book_by_isbn.get(book_key.upper()) or book_by_title.get(book_key.lower())
                        if not bid:
                            raise ValidationError(f"Livre introuvable : {book_key}")

                        d_emp = parse_date(data["date_emprunt"], "Date d'emprunt") if data.get("date_emprunt") else date.today()
                        d_prev = (
                            parse_date(data["date_retour_prevue"], "Retour prévu")
                            if data.get("date_retour_prevue")
                            else d_emp + timedelta(days=default_loan_days)
                        )
                        if d_prev < d_emp:
                            raise ValidationError("Retour prévu < date d'emprunt.")

                        d_eff = (
                            parse_date(data["date_retour_effective"], "Retour effectif")
                            if data.get("date_retour_effective")
                            else None
                        )
                        raw_st = _norm(data.get("statut", ""))
                        if d_eff is not None or raw_st in {"retourne", "returned", "clos"}:
                            statut = "retourne"
                            if d_eff is None:
                                d_eff = d_prev
                        else:
                            statut = "en_retard" if d_prev < date.today() else "en_cours"

                        if statut != "retourne":
                            cursor.execute(
                                "SELECT quantite_disponible FROM livres WHERE id = %s FOR UPDATE",
                                (bid,),
                            )
                            dispo = cursor.fetchone()["quantite_disponible"]
                            if dispo <= 0:
                                raise ValidationError(f"Stock épuisé pour « {book_key} ».")
                            cursor.execute(
                                "UPDATE livres SET quantite_disponible = quantite_disponible - 1 WHERE id = %s",
                                (bid,),
                            )

                        cursor.execute(
                            """
                            INSERT INTO locations
                                (utilisateur_id, livre_id, date_emprunt, date_retour_prevue, date_retour_effective, statut)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (uid, bid, d_emp, d_prev, d_eff, statut),
                        )
                        created += 1
                except ValidationError as exc:
                    errors.append(f"Ligne {idx} : {exc}")

        AuditService.log(
            actor,
            "IMPORT",
            IMPORT_SCHEMAS[entity]["label"],
            f"Créés: {created}, Mis à jour: {updated}, Ignorés: {skipped}, Erreurs: {len(errors)}.",
        )
        return {"created": created, "updated": updated, "skipped": skipped, "errors": errors}

    # ------------------------------------------------------------------
    # Génération de modèles CSV / XLSX
    # ------------------------------------------------------------------
    @staticmethod
    def generate_template(entity: str, output_path: str | Path) -> Path:
        if entity not in TEMPLATE_SAMPLES:
            raise ValidationError("Type de modèle inconnu.")
        headers, sample_rows = TEMPLATE_SAMPLES[entity]
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == ".xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = entity.capitalize()
            ws.append(headers)
            for row in sample_rows:
                ws.append(row)
            ImportExportService._style_worksheet(ws, headers)
            wb.save(path)
        else:
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh, delimiter=";")
                writer.writerow(headers)
                writer.writerows(sample_rows)
        return path

    # ------------------------------------------------------------------
    # Exportation multi-format stylisée
    # ------------------------------------------------------------------
    @staticmethod
    def _style_worksheet(ws, headers: list[str]) -> None:
        header_fill = PatternFill(start_color="0F2740", end_color="0F2740", fill_type="solid")
        header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        zebra_fill = PatternFill(start_color="F5F4F0", end_color="F5F4F0", fill_type="solid")
        body_font = Font(name="Segoe UI", size=9.5, color="0F172A")

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 26

        for r_idx in range(2, ws.max_row + 1):
            for c_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=r_idx, column=c_idx)
                cell.font = body_font
                if r_idx % 2 == 1:
                    cell.fill = zebra_fill

        for col_idx, h in enumerate(headers, start=1):
            max_len = len(str(h))
            for r_idx in range(2, min(ws.max_row + 1, 250)):
                val = ws.cell(row=r_idx, column=col_idx).value
                if val is not None:
                    max_len = max(max_len, min(len(str(val)), 50))
            ws.column_dimensions[get_column_letter(col_idx)].width = max(12, max_len + 4)

        ws.freeze_panes = "A2"

    @staticmethod
    def _fetch_export_rows(dataset: str) -> tuple[str, list[str], list[dict[str, Any]]]:
        with DatabaseManager.get_connection() as (_, cursor):
            if dataset == "livres":
                cursor.execute(
                    """
                    SELECT l.id, l.isbn, l.titre, l.auteur, l.editeur,
                           c.nom AS categorie, l.annee_publication,
                           l.quantite_totale, l.quantite_disponible, l.description
                    FROM livres l
                    INNER JOIN categories c ON c.id = l.categorie_id
                    ORDER BY l.id ASC
                    """
                )
                return ("Catalogue des livres", ["id", "isbn", "titre", "auteur", "editeur", "categorie", "annee_publication", "quantite_totale", "quantite_disponible", "description"], cursor.fetchall())

            if dataset == "categories":
                cursor.execute(
                    """
                    SELECT c.id, c.nom, c.description, COUNT(l.id) AS nb_livres
                    FROM categories c
                    LEFT JOIN livres l ON l.categorie_id = c.id
                    GROUP BY c.id, c.nom, c.description
                    ORDER BY c.nom ASC
                    """
                )
                return ("Catégories", ["id", "nom", "description", "nb_livres"], cursor.fetchall())

            if dataset == "etudiants":
                cursor.execute(
                    """
                    SELECT id, matricule, nom, prenom, email, telephone, statut, date_creation
                    FROM utilisateurs
                    WHERE role = 'etudiant'
                    ORDER BY matricule ASC
                    """
                )
                return ("Étudiants", ["id", "matricule", "nom", "prenom", "email", "telephone", "statut", "date_creation"], cursor.fetchall())

            if dataset in {"locations", "retards"}:
                cond = "WHERE loc.statut = 'en_retard'" if dataset == "retards" else ""
                cursor.execute(
                    f"""
                    SELECT loc.id, u.matricule AS etudiant_matricule,
                           CONCAT(u.prenom, ' ', u.nom) AS etudiant_nom,
                           l.isbn AS livre_isbn, l.titre AS livre_titre,
                           loc.date_emprunt, loc.date_retour_prevue, loc.date_retour_effective,
                           loc.statut
                    FROM locations loc
                    INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                    INNER JOIN livres l ON l.id = loc.livre_id
                    {cond}
                    ORDER BY loc.date_emprunt DESC, loc.id DESC
                    """
                )
                title = "Locations en retard" if dataset == "retards" else "Historique des locations"
                return (title, ["id", "etudiant_matricule", "etudiant_nom", "livre_isbn", "livre_titre", "date_emprunt", "date_retour_prevue", "date_retour_effective", "statut"], cursor.fetchall())

            if dataset == "reservations":
                cursor.execute(
                    """
                    SELECT r.id, u.matricule AS etudiant_matricule,
                           CONCAT(u.prenom, ' ', u.nom) AS etudiant_nom,
                           l.titre AS livre_titre, r.date_reservation, r.date_expiration,
                           r.statut, r.notes
                    FROM reservations r
                    INNER JOIN utilisateurs u ON u.id = r.utilisateur_id
                    INNER JOIN livres l ON l.id = r.livre_id
                    ORDER BY r.date_reservation DESC
                    """
                )
                return ("Réservations", ["id", "etudiant_matricule", "etudiant_nom", "livre_titre", "date_reservation", "date_expiration", "statut", "notes"], cursor.fetchall())

            if dataset == "audit_logs":
                cursor.execute(
                    """
                    SELECT id, date_action, utilisateur_nom, action, entite, details
                    FROM audit_logs
                    ORDER BY date_action DESC, id DESC
                    """
                )
                return ("Journal d'audit", ["id", "date_action", "utilisateur_nom", "action", "entite", "details"], cursor.fetchall())

        raise ValidationError(f"Jeu de données inconnu : {dataset}")

    @classmethod
    def export_dataset(cls, current_user: dict, dataset: str, output_path: str | Path) -> int:
        actor = require_admin(current_user)
        title, headers, rows = cls._fetch_export_rows(dataset)
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ext = path.suffix.lower()

        if ext == ".xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = title[:31]
            ws.append(headers)
            for row in rows:
                vals = []
                for h in headers:
                    v = row.get(h)
                    if isinstance(v, (datetime, date)):
                        vals.append(v.strftime("%d/%m/%Y %H:%M") if isinstance(v, datetime) else v.strftime("%d/%m/%Y"))
                    else:
                        vals.append(v)
                ws.append(vals)
            cls._style_worksheet(ws, headers)
            wb.save(path)
        elif ext == ".json":
            path.write_text(
                json.dumps(rows, ensure_ascii=False, indent=2, default=_json_default),
                encoding="utf-8",
            )
        else:
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh, delimiter=";")
                writer.writerow(headers)
                for row in rows:
                    vals = []
                    for h in headers:
                        v = row.get(h)
                        if isinstance(v, (datetime, date)):
                            vals.append(v.strftime("%Y-%m-%d %H:%M:%S") if isinstance(v, datetime) else v.strftime("%Y-%m-%d"))
                        else:
                            vals.append("" if v is None else v)
                    writer.writerow(vals)

        AuditService.log(actor, "EXPORT", title, f"Export de {len(rows)} ligne(s) vers {path.name}.")
        return len(rows)

    # ------------------------------------------------------------------
    # Sauvegarde complète & Restauration JSON
    # ------------------------------------------------------------------
    @classmethod
    def export_full_backup(cls, current_user: dict, output_path: str | Path) -> dict[str, int]:
        actor = require_admin(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute("SELECT nom, description FROM categories ORDER BY id")
            categories = cursor.fetchall()

            cursor.execute(
                """
                SELECT l.isbn, l.titre, l.auteur, l.editeur, c.nom AS categorie,
                       l.annee_publication, l.description, l.quantite_totale, l.quantite_disponible, l.date_ajout
                FROM livres l
                INNER JOIN categories c ON c.id = l.categorie_id
                ORDER BY l.id
                """
            )
            livres = cursor.fetchall()

            cursor.execute(
                """
                SELECT nom, prenom, identifiant, email, matricule, telephone, role, statut, date_creation
                FROM utilisateurs
                WHERE role = 'etudiant'
                ORDER BY id
                """
            )
            etudiants = cursor.fetchall()

            cursor.execute(
                """
                SELECT u.matricule AS etudiant_matricule, u.email AS etudiant_email,
                       l.isbn AS livre_isbn, l.titre AS livre_titre,
                       loc.date_emprunt, loc.date_retour_prevue, loc.date_retour_effective, loc.statut
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                ORDER BY loc.id
                """
            )
            locations = cursor.fetchall()

            cursor.execute("SELECT cle, valeur FROM parametres")
            parametres = {r["cle"]: r["valeur"] for r in cursor.fetchall()}

        backup = {
            "app": "BiblioDesk",
            "version": APP_VERSION,
            "exported_at": datetime.now().isoformat(),
            "categories": categories,
            "livres": livres,
            "etudiants": etudiants,
            "locations": locations,
            "parametres": parametres,
        }
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(backup, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")

        counts = {
            "categories": len(categories),
            "livres": len(livres),
            "etudiants": len(etudiants),
            "locations": len(locations),
        }
        AuditService.log(
            actor,
            "BACKUP",
            "Sauvegarde complète",
            f"Archive JSON créée ({path.name}) : {counts}.",
        )
        return counts

    @classmethod
    def restore_full_backup(
        cls, current_user: dict, file_path: str | Path, default_student_password: str = "Etudiant@2026"
    ) -> dict[str, int]:
        actor = require_admin(current_user)
        path = Path(file_path)
        if not path.exists():
            raise ValidationError("Fichier de sauvegarde introuvable.")
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"Sauvegarde JSON corrompue ou invalide : {exc}") from exc
        if not isinstance(data, dict) or data.get("app") != "BiblioDesk":
            raise ValidationError("Ce fichier n'est pas une sauvegarde BiblioDesk valide.")

        added = {"categories": 0, "livres": 0, "etudiants": 0, "locations": 0, "parametres": 0}
        pwd_hash = hash_password(default_student_password)

        with DatabaseManager.transaction() as (_, cursor):
            # 1. Catégories
            cursor.execute("SELECT id, LOWER(nom) AS nom FROM categories")
            cat_map = {r["nom"]: r["id"] for r in cursor.fetchall()}
            for c in data.get("categories", []):
                nom = (c.get("nom") or "").strip()
                if nom and nom.lower() not in cat_map:
                    cursor.execute("INSERT INTO categories (nom, description) VALUES (%s, %s)", (nom, c.get("description")))
                    cat_map[nom.lower()] = cursor.lastrowid
                    added["categories"] += 1

            # 2. Livres
            cursor.execute("SELECT id, UPPER(isbn) AS isbn, LOWER(titre) AS titre FROM livres")
            b_rows = cursor.fetchall()
            book_isbn = {r["isbn"]: r["id"] for r in b_rows if r["isbn"]}
            book_title = {r["titre"]: r["id"] for r in b_rows}
            for b in data.get("livres", []):
                titre = (b.get("titre") or "").strip()
                isbn = (b.get("isbn") or "").strip().upper() or None
                if not titre:
                    continue
                if (isbn and isbn in book_isbn) or (titre.lower() in book_title):
                    continue
                cat_id = cat_map.get((b.get("categorie") or "").strip().lower())
                if not cat_id:
                    continue
                q_tot = max(1, int(b.get("quantite_totale") or 1))
                q_dispo = max(0, min(q_tot, int(b.get("quantite_disponible") if b.get("quantite_disponible") is not None else q_tot)))
                cursor.execute(
                    """
                    INSERT INTO livres
                        (isbn, titre, auteur, editeur, categorie_id, annee_publication,
                         description, quantite_totale, quantite_disponible)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (isbn, titre, b.get("auteur") or "Inconnu", b.get("editeur"), cat_id, b.get("annee_publication"), b.get("description"), q_tot, q_dispo),
                )
                new_id = cursor.lastrowid
                if isbn:
                    book_isbn[isbn] = new_id
                book_title[titre.lower()] = new_id
                added["livres"] += 1

            # 3. Étudiants
            cursor.execute("SELECT id, LOWER(email) AS email, UPPER(matricule) AS mat FROM utilisateurs")
            u_rows = cursor.fetchall()
            u_email = {r["email"]: r["id"] for r in u_rows}
            u_mat = {r["mat"]: r["id"] for r in u_rows if r["mat"]}
            for u in data.get("etudiants", []):
                email = (u.get("email") or "").strip().lower()
                mat = (u.get("matricule") or "").strip().upper() or None
                if not email or email in u_email or (mat and mat in u_mat):
                    continue
                cursor.execute(
                    """
                    INSERT INTO utilisateurs
                        (nom, prenom, identifiant, email, matricule, telephone, mot_de_passe, role, statut)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'etudiant', %s)
                    """,
                    (
                        u.get("nom") or "",
                        u.get("prenom") or "",
                        u.get("identifiant") or (mat.lower() if mat else None),
                        email,
                        mat,
                        u.get("telephone"),
                        pwd_hash,
                        u.get("statut") if u.get("statut") in {"actif", "inactif"} else "actif",
                    ),
                )
                new_id = cursor.lastrowid
                u_email[email] = new_id
                if mat:
                    u_mat[mat] = new_id
                added["etudiants"] += 1

            # 4. Paramètres
            for k, v in (data.get("parametres") or {}).items():
                cursor.execute(
                    "INSERT INTO parametres (cle, valeur) VALUES (%s, %s) ON DUPLICATE KEY UPDATE valeur = VALUES(valeur)",
                    (k, str(v)),
                )
                added["parametres"] += 1

        AuditService.log(
            actor,
            "RESTORE",
            "Sauvegarde complète",
            f"Restauration JSON ({path.name}) : {added}.",
        )
        return added
