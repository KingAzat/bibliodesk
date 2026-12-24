"""Contrôleur de gestion des étudiants et des administrateurs."""

from __future__ import annotations

from typing import Optional

from controllers.auth_controller import AuthController
from services.utilisateur_service import UtilisateurService


class UtilisateurController:
    """Orchestre les opérations CRUD sur les étudiants et les administrateurs."""

    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    # Étudiants
    def list_students(self, search: str = "", statut: Optional[str] = None) -> list[dict]:
        return UtilisateurService.list_students(
            self.auth.current_user, search=search, statut=statut  # type: ignore[arg-type]
        )

    def create_student(
        self,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: Optional[str],
        password: str,
        statut: str = "actif",
    ) -> dict:
        return UtilisateurService.create_student(
            self.auth.current_user,  # type: ignore[arg-type]
            nom=nom,
            prenom=prenom,
            matricule=matricule,
            email=email,
            telephone=telephone,
            password=password,
            statut=statut,
        )

    def update_student(
        self,
        student_id: int,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: Optional[str],
        statut: str = "actif",
        password: Optional[str] = None,
    ) -> dict:
        return UtilisateurService.update_student(
            self.auth.current_user,  # type: ignore[arg-type]
            student_id=student_id,
            nom=nom,
            prenom=prenom,
            matricule=matricule,
            email=email,
            telephone=telephone,
            statut=statut,
            password=password,
        )

    def delete_student(self, student_id: int) -> None:
        UtilisateurService.delete_student(
            self.auth.current_user, student_id=student_id  # type: ignore[arg-type]
        )

    # Administrateurs
    def list_admins(self, search: str = "", statut: Optional[str] = None) -> list[dict]:
        return UtilisateurService.list_admins(
            self.auth.current_user, search=search, statut=statut  # type: ignore[arg-type]
        )

    def create_admin(
        self,
        nom: str,
        prenom: str,
        identifiant: str,
        email: str,
        password: str,
        role: str = "admin",
        telephone: Optional[str] = None,
        statut: str = "actif",
    ) -> dict:
        return UtilisateurService.create_admin(
            self.auth.current_user,  # type: ignore[arg-type]
            nom=nom,
            prenom=prenom,
            identifiant=identifiant,
            email=email,
            password=password,
            role=role,
            telephone=telephone,
            statut=statut,
        )

    def update_admin(
        self,
        admin_id: int,
        nom: str,
        prenom: str,
        identifiant: str,
        email: str,
        role: str,
        statut: str,
        telephone: Optional[str] = None,
        password: Optional[str] = None,
    ) -> dict:
        return UtilisateurService.update_admin(
            self.auth.current_user,  # type: ignore[arg-type]
            admin_id=admin_id,
            nom=nom,
            prenom=prenom,
            identifiant=identifiant,
            email=email,
            role=role,
            statut=statut,
            telephone=telephone,
            password=password,
        )

    def toggle_admin_status(self, admin_id: int) -> dict:
        return UtilisateurService.toggle_admin_status(
            self.auth.current_user, admin_id=admin_id  # type: ignore[arg-type]
        )

    def delete_admin(self, admin_id: int) -> None:
        UtilisateurService.delete_admin(
            self.auth.current_user, admin_id=admin_id  # type: ignore[arg-type]
        )
