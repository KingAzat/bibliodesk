"""Modèle Livre."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Livre:
    id: int
    titre: str
    auteur: str
    categorie_id: int
    quantite_totale: int
    quantite_disponible: int
    isbn: Optional[str] = None
    editeur: Optional[str] = None
    annee_publication: Optional[int] = None
    description: Optional[str] = None
    date_ajout: Optional[datetime] = None
    categorie_nom: Optional[str] = None

    @property
    def code(self) -> str:
        return f"L{self.id:03d}"

    @property
    def est_disponible(self) -> bool:
        return self.quantite_disponible > 0
