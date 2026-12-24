"""Contrôleur de gestion des catégories de livres."""

from __future__ import annotations

from typing import Optional

from controllers.auth_controller import AuthController
from services.categorie_service import CategorieService


class CategorieController:
    """Orchestre les opérations sur les catégories."""

    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    def list_categories(self, search: str = "") -> list[dict]:
        return CategorieService.list_categories(
            self.auth.current_user, search=search  # type: ignore[arg-type]
        )

    def create_category(self, nom: str, description: str = "") -> dict:
        return CategorieService.create_category(
            self.auth.current_user, nom=nom, description=description  # type: ignore[arg-type]
        )

    def update_category(self, category_id: int, nom: str, description: str = "") -> dict:
        return CategorieService.update_category(
            self.auth.current_user,  # type: ignore[arg-type]
            category_id=category_id,
            nom=nom,
            description=description,
        )

    def delete_category(
        self, category_id: int, reassign_to_category_id: Optional[int] = None
    ) -> None:
        CategorieService.delete_category(
            self.auth.current_user,  # type: ignore[arg-type]
            category_id=category_id,
            reassign_to_category_id=reassign_to_category_id,
        )
