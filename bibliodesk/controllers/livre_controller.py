"""Contrôleur de gestion des livres."""

from __future__ import annotations

from typing import Optional

from controllers.auth_controller import AuthController
from services.livre_service import LivreService


class LivreController:
    """Orchestre les opérations CRUD et recherches sur le catalogue."""

    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    def list_books(
        self,
        search: str = "",
        categorie_id: Optional[int] = None,
        availability: Optional[str] = None,
    ) -> list[dict]:
        return LivreService.list_books(
            current_user=self.auth.current_user,  # type: ignore[arg-type]
            search=search,
            categorie_id=categorie_id,
            availability=availability,
        )

    def get_book(self, book_id: int) -> Optional[dict]:
        return LivreService.get_book(self.auth.current_user, book_id)  # type: ignore[arg-type]

    def create_book(
        self,
        titre: str,
        auteur: str,
        categorie_id: int,
        quantite_totale: int | str,
        isbn: Optional[str] = None,
        editeur: Optional[str] = None,
        annee_publication: Optional[int | str] = None,
        description: Optional[str] = None,
    ) -> dict:
        return LivreService.create_book(
            current_user=self.auth.current_user,  # type: ignore[arg-type]
            titre=titre,
            auteur=auteur,
            categorie_id=categorie_id,
            quantite_totale=quantite_totale,
            isbn=isbn,
            editeur=editeur,
            annee_publication=annee_publication,
            description=description,
        )

    def update_book(
        self,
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
        return LivreService.update_book(
            current_user=self.auth.current_user,  # type: ignore[arg-type]
            book_id=book_id,
            titre=titre,
            auteur=auteur,
            categorie_id=categorie_id,
            quantite_totale=quantite_totale,
            isbn=isbn,
            editeur=editeur,
            annee_publication=annee_publication,
            description=description,
        )

    def delete_book(self, book_id: int) -> None:
        LivreService.delete_book(self.auth.current_user, book_id)  # type: ignore[arg-type]
