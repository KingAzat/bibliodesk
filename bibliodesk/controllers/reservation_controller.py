"""Contrôleur de gestion des réservations."""

from __future__ import annotations

from typing import Optional

from controllers.auth_controller import AuthController
from services.reservation_service import ReservationService


class ReservationController:
    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    def list_reservations(self, search: str = "", statut: Optional[str] = None) -> list[dict]:
        return ReservationService.list_reservations(
            self.auth.current_user, search=search, statut=statut  # type: ignore[arg-type]
        )

    def create_reservation(
        self, livre_id: int, utilisateur_id: Optional[int] = None, notes: str = ""
    ) -> dict:
        return ReservationService.create_reservation(
            self.auth.current_user,  # type: ignore[arg-type]
            livre_id=livre_id,
            utilisateur_id=utilisateur_id,
            notes=notes,
        )

    def validate_reservation(self, reservation_id: int) -> dict:
        return ReservationService.validate_reservation(
            self.auth.current_user, reservation_id  # type: ignore[arg-type]
        )

    def cancel_reservation(self, reservation_id: int) -> None:
        ReservationService.cancel_reservation(
            self.auth.current_user, reservation_id  # type: ignore[arg-type]
        )

    def convert_to_loan(self, reservation_id: int) -> dict:
        return ReservationService.convert_to_loan(
            self.auth.current_user, reservation_id  # type: ignore[arg-type]
        )
