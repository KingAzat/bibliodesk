"""Contrôleur de gestion des locations et des statistiques."""

from __future__ import annotations

from datetime import date
from typing import Optional

from controllers.auth_controller import AuthController
from services.location_service import LocationService
from services.statistiques_service import StatistiquesService


class LocationController:
    """Orchestre emprunts, retours, paramètres de durée et statistiques."""

    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    def list_locations(
        self,
        search: str = "",
        statut: Optional[str] = None,
        utilisateur_id: Optional[int] = None,
    ) -> list[dict]:
        return LocationService.list_locations(
            self.auth.current_user,  # type: ignore[arg-type]
            search=search,
            statut=statut,
            utilisateur_id=utilisateur_id,
        )

    def create_location(
        self,
        utilisateur_id: int,
        livre_id: int,
        date_emprunt: Optional[date | str] = None,
        date_retour_prevue: Optional[date | str] = None,
    ) -> dict:
        return LocationService.create_location(
            self.auth.current_user,  # type: ignore[arg-type]
            utilisateur_id=utilisateur_id,
            livre_id=livre_id,
            date_emprunt=date_emprunt,
            date_retour_prevue=date_retour_prevue,
        )

    def update_location(
        self,
        location_id: int,
        date_emprunt: date | str,
        date_retour_prevue: date | str,
    ) -> dict:
        return LocationService.update_location(
            self.auth.current_user,  # type: ignore[arg-type]
            location_id=location_id,
            date_emprunt=date_emprunt,
            date_retour_prevue=date_retour_prevue,
        )

    def return_book(
        self,
        location_id: int,
        date_retour_effective: Optional[date | str] = None,
    ) -> dict:
        return LocationService.return_book(
            self.auth.current_user,  # type: ignore[arg-type]
            location_id=location_id,
            date_retour_effective=date_retour_effective,
        )

    def extend_location(
        self,
        location_id: int,
        extra_days: Optional[int] = None,
    ) -> dict:
        return LocationService.extend_location(
            self.auth.current_user,  # type: ignore[arg-type]
            location_id=location_id,
            extra_days=extra_days,
        )

    def delete_location(self, location_id: int) -> None:
        LocationService.delete_location(
            self.auth.current_user, location_id=location_id  # type: ignore[arg-type]
        )

    def get_default_loan_days(self) -> int:
        return LocationService.get_default_loan_days()

    def set_default_loan_days(self, days: int | str) -> int:
        return LocationService.set_default_loan_days(
            self.auth.current_user, days=days  # type: ignore[arg-type]
        )

    def get_admin_dashboard_stats(self, months: int = 12) -> dict:
        return StatistiquesService.get_admin_dashboard_stats(
            self.auth.current_user, months=months  # type: ignore[arg-type]
        )

    def get_student_dashboard_stats(self) -> dict:
        return StatistiquesService.get_student_dashboard_stats(
            self.auth.current_user  # type: ignore[arg-type]
        )
