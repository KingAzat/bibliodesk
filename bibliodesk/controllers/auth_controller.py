"""Contrôleur d'authentification, session et profil utilisateur."""

from __future__ import annotations

from typing import Optional

from services.auth_service import AuthService
from utils.security import is_admin_role


class AuthController:
    """Gère la session de l'utilisateur connecté et les actions d'authentification."""

    def __init__(self) -> None:
        self.current_user: Optional[dict] = None

    def login(self, identifier: str, password: str) -> dict:
        user = AuthService.login(identifier, password)
        self.current_user = user
        return user

    def register_student(
        self,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: str,
        password: str,
        confirm_password: str,
    ) -> dict:
        return AuthService.register_student(
            nom=nom,
            prenom=prenom,
            matricule=matricule,
            email=email,
            telephone=telephone,
            password=password,
            confirm_password=confirm_password,
        )

    def logout(self) -> None:
        self.current_user = None

    def is_authenticated(self) -> bool:
        return self.current_user is not None

    def is_admin(self) -> bool:
        return bool(self.current_user and is_admin_role(self.current_user.get("role")))

    def refresh_profile(self) -> Optional[dict]:
        if not self.current_user:
            return None
        updated = AuthService.get_user_by_id(self.current_user["id"])
        self.current_user = updated
        return updated

    def update_profile(
        self,
        nom: str,
        prenom: str,
        email: str,
        telephone: Optional[str],
        photo_source_path: Optional[str] = None,
    ) -> dict:
        updated = AuthService.update_profile(
            current_user=self.current_user,  # type: ignore[arg-type]
            nom=nom,
            prenom=prenom,
            email=email,
            telephone=telephone,
            photo_source_path=photo_source_path,
        )
        self.current_user = updated
        return updated

    def change_password(
        self, old_password: str, new_password: str, confirm_password: str
    ) -> None:
        AuthService.change_password(
            current_user=self.current_user,  # type: ignore[arg-type]
            old_password=old_password,
            new_password=new_password,
            confirm_password=confirm_password,
        )
