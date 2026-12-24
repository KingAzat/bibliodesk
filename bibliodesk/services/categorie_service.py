"""Service métier de gestion des catégories de livres."""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.security import require_admin, require_authenticated
from utils.validators import ValidationError, require_non_empty


class CategoryHasBooksError(ValidationError):
    """Erreur spécifique lorsqu'une catégorie contient encore des livres."""


class CategorieService:
    """CRUD et recherche sur les catégories de livres."""

    @staticmethod
    def list_categories(current_user: dict, search: str = "") -> list[dict]:
        """Retourne les catégories avec le nombre de livres associés."""
        require_authenticated(current_user)
        term = f"%{(search or '').strip()}%"
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT c.id, c.nom, c.description, COUNT(l.id) AS nb_livres
                FROM categories c
                LEFT JOIN livres l ON l.categorie_id = c.id
                WHERE c.nom LIKE %s OR COALESCE(c.description, '') LIKE %s
                GROUP BY c.id, c.nom, c.description
                ORDER BY c.nom ASC
                """,
                (term, term),
            )
            return cursor.fetchall()

    @staticmethod
    def get_category(current_user: dict, category_id: int) -> Optional[dict]:
        """Retourne une catégorie par son identifiant."""
        require_authenticated(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT c.id, c.nom, c.description, COUNT(l.id) AS nb_livres
                FROM categories c
                LEFT JOIN livres l ON l.categorie_id = c.id
                WHERE c.id = %s
                GROUP BY c.id, c.nom, c.description
                """,
                (category_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def create_category(current_user: dict, nom: str, description: str = "") -> dict:
        """Crée une nouvelle catégorie (administrateur requis)."""
        require_admin(current_user)
        nom_clean = require_non_empty(nom, "Nom de la catégorie")
        desc_clean = (description or "").strip() or None

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM categories WHERE LOWER(nom) = LOWER(%s) LIMIT 1",
                (nom_clean,),
            )
            if cursor.fetchone():
                raise ValidationError("Une catégorie portant ce nom existe déjà.")

            cursor.execute(
                "INSERT INTO categories (nom, description) VALUES (%s, %s)",
                (nom_clean, desc_clean),
            )
            new_id = cursor.lastrowid
            cursor.execute(
                "SELECT id, nom, description, 0 AS nb_livres FROM categories WHERE id = %s",
                (new_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def update_category(
        current_user: dict, category_id: int, nom: str, description: str = ""
    ) -> dict:
        """Met à jour une catégorie existante (administrateur requis)."""
        require_admin(current_user)
        nom_clean = require_non_empty(nom, "Nom de la catégorie")
        desc_clean = (description or "").strip() or None

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM categories WHERE id = %s LIMIT 1", (category_id,)
            )
            if not cursor.fetchone():
                raise ValidationError("Catégorie introuvable.")

            cursor.execute(
                "SELECT id FROM categories WHERE LOWER(nom) = LOWER(%s) AND id <> %s LIMIT 1",
                (nom_clean, category_id),
            )
            if cursor.fetchone():
                raise ValidationError("Une autre catégorie porte déjà ce nom.")

            cursor.execute(
                "UPDATE categories SET nom = %s, description = %s WHERE id = %s",
                (nom_clean, desc_clean, category_id),
            )
            cursor.execute(
                """
                SELECT c.id, c.nom, c.description, COUNT(l.id) AS nb_livres
                FROM categories c
                LEFT JOIN livres l ON l.categorie_id = c.id
                WHERE c.id = %s
                GROUP BY c.id, c.nom, c.description
                """,
                (category_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def delete_category(
        current_user: dict,
        category_id: int,
        reassign_to_category_id: Optional[int] = None,
    ) -> None:
        """Supprime une catégorie, avec réaffectation optionnelle des livres."""
        require_admin(current_user)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, nom FROM categories WHERE id = %s LIMIT 1", (category_id,)
            )
            cat = cursor.fetchone()
            if not cat:
                raise ValidationError("Catégorie introuvable.")

            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM livres WHERE categorie_id = %s",
                (category_id,),
            )
            book_count = cursor.fetchone()["cnt"]

            if book_count > 0:
                if reassign_to_category_id is None:
                    raise CategoryHasBooksError(
                        f"Impossible de supprimer « {cat['nom']} » : {book_count} livre(s) "
                        "y sont rattachés. Réaffectez-les d'abord vers une autre catégorie."
                    )
                if reassign_to_category_id == category_id:
                    raise ValidationError(
                        "La catégorie de réaffectation doit être différente de la catégorie supprimée."
                    )
                cursor.execute(
                    "SELECT id FROM categories WHERE id = %s LIMIT 1",
                    (reassign_to_category_id,),
                )
                if not cursor.fetchone():
                    raise ValidationError("La catégorie de réaffectation sélectionnée n'existe pas.")

                cursor.execute(
                    "UPDATE livres SET categorie_id = %s WHERE categorie_id = %s",
                    (reassign_to_category_id, category_id),
                )

            cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
