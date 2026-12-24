"""Service métier de gestion du catalogue de livres."""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.security import require_admin, require_authenticated
from utils.validators import (
    ValidationError,
    parse_optional_year,
    parse_positive_int,
    require_non_empty,
    validate_isbn,
)


class LivreService:
    """CRUD, recherche, filtrage et cohérence du stock des livres."""

    @staticmethod
    def list_books(
        current_user: dict,
        search: str = "",
        categorie_id: Optional[int] = None,
        availability: Optional[str] = None,
    ) -> list[dict]:
        """Liste les livres avec filtres par texte, catégorie et disponibilité."""
        require_authenticated(current_user)

        where_clauses = ["1=1"]
        params: list = []

        cleaned_search = (search or "").strip()
        if cleaned_search:
            like = f"%{cleaned_search}%"
            where_clauses.append(
                "(l.titre LIKE %s OR l.auteur LIKE %s OR COALESCE(l.isbn, '') LIKE %s "
                "OR COALESCE(l.editeur, '') LIKE %s OR c.nom LIKE %s "
                "OR CONCAT('L', LPAD(l.id, 3, '0')) LIKE %s)"
            )
            params.extend([like, like, like, like, like, like])

        if categorie_id is not None:
            where_clauses.append("l.categorie_id = %s")
            params.append(int(categorie_id))

        if availability == "disponible":
            where_clauses.append("l.quantite_disponible > 0")
        elif availability == "indisponible":
            where_clauses.append("l.quantite_disponible = 0")

        sql = f"""
            SELECT l.id, l.isbn, l.titre, l.auteur, l.editeur, l.categorie_id,
                   c.nom AS categorie_nom, l.annee_publication, l.description,
                   l.quantite_totale, l.quantite_disponible, l.date_ajout
            FROM livres l
            INNER JOIN categories c ON c.id = l.categorie_id
            WHERE {' AND '.join(where_clauses)}
            ORDER BY l.id ASC
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @staticmethod
    def get_book(current_user: dict, book_id: int) -> Optional[dict]:
        """Retourne les détails complets d'un livre."""
        require_authenticated(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT l.id, l.isbn, l.titre, l.auteur, l.editeur, l.categorie_id,
                       c.nom AS categorie_nom, l.annee_publication, l.description,
                       l.quantite_totale, l.quantite_disponible, l.date_ajout
                FROM livres l
                INNER JOIN categories c ON c.id = l.categorie_id
                WHERE l.id = %s
                LIMIT 1
                """,
                (book_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def create_book(
        current_user: dict,
        titre: str,
        auteur: str,
        categorie_id: int,
        quantite_totale: int | str,
        isbn: Optional[str] = None,
        editeur: Optional[str] = None,
        annee_publication: Optional[int | str] = None,
        description: Optional[str] = None,
    ) -> dict:
        """Ajoute un nouveau livre au catalogue (administrateur requis)."""
        require_admin(current_user)

        titre_clean = require_non_empty(titre, "Titre")
        auteur_clean = require_non_empty(auteur, "Auteur")
        isbn_clean = validate_isbn(isbn)
        editeur_clean = (editeur or "").strip() or None
        annee_clean = parse_optional_year(annee_publication)
        desc_clean = (description or "").strip() or None
        qte_totale = parse_positive_int(quantite_totale, "Quantité totale", min_val=1)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM categories WHERE id = %s LIMIT 1", (int(categorie_id),)
            )
            if not cursor.fetchone():
                raise ValidationError("La catégorie sélectionnée est introuvable.")

            if isbn_clean:
                cursor.execute(
                    "SELECT id FROM livres WHERE UPPER(isbn) = UPPER(%s) LIMIT 1",
                    (isbn_clean,),
                )
                if cursor.fetchone():
                    raise ValidationError("Un livre avec cet ISBN existe déjà.")

            cursor.execute(
                """
                INSERT INTO livres
                    (isbn, titre, auteur, editeur, categorie_id, annee_publication,
                     description, quantite_totale, quantite_disponible)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    isbn_clean,
                    titre_clean,
                    auteur_clean,
                    editeur_clean,
                    int(categorie_id),
                    annee_clean,
                    desc_clean,
                    qte_totale,
                    qte_totale,
                ),
            )
            new_id = cursor.lastrowid
            cursor.execute(
                """
                SELECT l.*, c.nom AS categorie_nom
                FROM livres l
                INNER JOIN categories c ON c.id = l.categorie_id
                WHERE l.id = %s
                """,
                (new_id,),
            )
            created = cursor.fetchone()
        from services.audit_service import AuditService
        AuditService.log(current_user, "CREATE", "Livre", f"Ajout livre « {titre_clean} » (qté {qte_totale}).")
        return created

    @staticmethod
    def update_book(
        current_user: dict,
        book_id: int,
        titre: str,
        auteur: str,
        categorie_id: int,
        quantite_totale: int | str,
        isbn: Optional[str] = None,
        editeur: Optional[str] = None,
        annee_publication: Optional[int | str] = None,
        description: Optional[str] = None,
    ) -> dict:
        """Modifie un livre et ajuste la quantité disponible selon les emprunts actifs."""
        require_admin(current_user)

        titre_clean = require_non_empty(titre, "Titre")
        auteur_clean = require_non_empty(auteur, "Auteur")
        isbn_clean = validate_isbn(isbn)
        editeur_clean = (editeur or "").strip() or None
        annee_clean = parse_optional_year(annee_publication)
        desc_clean = (description or "").strip() or None
        new_qte_totale = parse_positive_int(quantite_totale, "Quantité totale", min_val=1)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM livres WHERE id = %s FOR UPDATE", (book_id,)
            )
            if not cursor.fetchone():
                raise ValidationError("Livre introuvable.")

            cursor.execute(
                "SELECT id FROM categories WHERE id = %s LIMIT 1", (int(categorie_id),)
            )
            if not cursor.fetchone():
                raise ValidationError("La catégorie sélectionnée est introuvable.")

            if isbn_clean:
                cursor.execute(
                    "SELECT id FROM livres WHERE UPPER(isbn) = UPPER(%s) AND id <> %s LIMIT 1",
                    (isbn_clean, book_id),
                )
                if cursor.fetchone():
                    raise ValidationError("Un autre livre possède déjà cet ISBN.")

            cursor.execute(
                """
                SELECT COUNT(*) AS active_count
                FROM locations
                WHERE livre_id = %s AND statut IN ('en_cours', 'en_retard')
                """,
                (book_id,),
            )
            active_loans = cursor.fetchone()["active_count"]
            if new_qte_totale < active_loans:
                raise ValidationError(
                    f"La quantité totale ne peut pas être inférieure au nombre d'emprunts "
                    f"actifs ({active_loans})."
                )

            new_qte_dispo = new_qte_totale - active_loans

            cursor.execute(
                """
                UPDATE livres
                SET isbn = %s, titre = %s, auteur = %s, editeur = %s,
                    categorie_id = %s, annee_publication = %s, description = %s,
                    quantite_totale = %s, quantite_disponible = %s
                WHERE id = %s
                """,
                (
                    isbn_clean,
                    titre_clean,
                    auteur_clean,
                    editeur_clean,
                    int(categorie_id),
                    annee_clean,
                    desc_clean,
                    new_qte_totale,
                    new_qte_dispo,
                    book_id,
                ),
            )

            cursor.execute(
                """
                SELECT l.*, c.nom AS categorie_nom
                FROM livres l
                INNER JOIN categories c ON c.id = l.categorie_id
                WHERE l.id = %s
                """,
                (book_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def delete_book(current_user: dict, book_id: int) -> None:
        """Supprime un livre s'il n'a ni emprunt actif ni historique bloquant."""
        require_admin(current_user)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, titre FROM livres WHERE id = %s FOR UPDATE", (book_id,)
            )
            book = cursor.fetchone()
            if not book:
                raise ValidationError("Livre introuvable.")

            cursor.execute(
                """
                SELECT COUNT(*) AS active_cnt
                FROM locations
                WHERE livre_id = %s AND statut IN ('en_cours', 'en_retard')
                """,
                (book_id,),
            )
            if cursor.fetchone()["active_cnt"] > 0:
                raise ValidationError(
                    f"Impossible de supprimer « {book['titre']} » : "
                    "des emprunts sont actuellement en cours ou en retard."
                )

            cursor.execute(
                "SELECT COUNT(*) AS hist_cnt FROM locations WHERE livre_id = %s",
                (book_id,),
            )
            if cursor.fetchone()["hist_cnt"] > 0:
                raise ValidationError(
                    f"Impossible de supprimer « {book['titre']} » car il est référencé "
                    "dans l'historique des locations (intégrité référentielle)."
                )

            cursor.execute("DELETE FROM livres WHERE id = %s", (book_id,))
        from services.audit_service import AuditService
        AuditService.log(current_user, "DELETE", "Livre", f"Suppression livre « {book['titre']} ».")
