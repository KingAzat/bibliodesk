"""Modèle Catégorie de livres."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Categorie:
    id: int
    nom: str
    description: Optional[str] = None
    nb_livres: int = 0
