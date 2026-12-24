"""Modèle Location (emprunt / retour)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass
class Location:
    id: int
    utilisateur_id: int
    livre_id: int
    date_emprunt: date
    date_retour_prevue: date
    date_retour_effective: Optional[date] = None
    statut: str = "en_cours"
    etudiant_nom: Optional[str] = None
    livre_titre: Optional[str] = None

    @property
    def code(self) -> str:
        return f"LOC{self.id:03d}"
