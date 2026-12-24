"""Modèle Utilisateur (étudiant ou administrateur)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Utilisateur:
    id: int
    nom: str
    prenom: str
    email: str
    role: str
    statut: str = "actif"
    identifiant: Optional[str] = None
    matricule: Optional[str] = None
    telephone: Optional[str] = None
    photo: Optional[str] = None
    date_creation: Optional[datetime] = None

    @property
    def nom_complet(self) -> str:
        return f"{self.prenom} {self.nom}".strip()

    @property
    def est_admin(self) -> bool:
        return self.role in {"super_admin", "admin"}
