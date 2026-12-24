"""Service central de gestion des paramètres de la bibliothèque."""

from __future__ import annotations

from config import (
    DEFAULT_EXTENSION_DAYS,
    DEFAULT_LOAN_DAYS,
    DEFAULT_MAX_LOANS_STUDENT,
    DEFAULT_RESERVATION_DAYS,
)
from database.connection import DatabaseManager
from services.audit_service import AuditService
from utils.security import require_admin
from utils.validators import ValidationError, parse_positive_int, validate_email

DEFAULT_SETTINGS = {
    "duree_emprunt_jours": str(DEFAULT_LOAN_DAYS),
    "max_emprunts_etudiant": str(DEFAULT_MAX_LOANS_STUDENT),
    "duree_prolongation_jours": str(DEFAULT_EXTENSION_DAYS),
    "duree_reservation_jours": str(DEFAULT_RESERVATION_DAYS),
    "nom_bibliotheque": "Bibliothèque Universitaire BiblioDesk",
    "email_contact": "contact@bibliodesk.com",
    "telephone_contact": "+226 25 00 00 00",
    "adresse_bibliotheque": "Ouagadougou, Burkina Faso",
}

_INT_KEYS = {
    "duree_emprunt_jours": ("Durée d'emprunt (jours)", 1),
    "max_emprunts_etudiant": ("Quota max d'emprunts par étudiant", 1),
    "duree_prolongation_jours": ("Durée de prolongation (jours)", 1),
    "duree_reservation_jours": ("Validité d'une réservation (jours)", 1),
}


class SettingsService:
    """Lecture et mise à jour sécurisée de la table parametres."""

    @staticmethod
    def get_all_settings() -> dict[str, str]:
        data = dict(DEFAULT_SETTINGS)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute("SELECT cle, valeur FROM parametres")
            for row in cursor.fetchall():
                data[row["cle"]] = str(row["valeur"])
        return data

    @classmethod
    def get_str(cls, key: str, default: str = "") -> str:
        return cls.get_all_settings().get(key, default)

    @classmethod
    def get_int(cls, key: str, default: int = 1) -> int:
        raw = cls.get_all_settings().get(key, str(default))
        try:
            val = int(raw)
            return val if val >= 1 else default
        except (ValueError, TypeError):
            return default

    @classmethod
    def update_settings(cls, current_user: dict, updates: dict[str, str]) -> dict[str, str]:
        actor = require_admin(current_user)
        cleaned: dict[str, str] = {}

        for key, value in updates.items():
            if key not in DEFAULT_SETTINGS:
                continue
            val = (str(value) if value is not None else "").strip()
            if key in _INT_KEYS:
                label, min_v = _INT_KEYS[key]
                cleaned[key] = str(parse_positive_int(val, label, min_val=min_v))
            elif key == "email_contact" and val:
                cleaned[key] = validate_email(val)
            elif key == "nom_bibliotheque" and not val:
                raise ValidationError("Le nom de la bibliothèque est obligatoire.")
            else:
                cleaned[key] = val[:250]

        with DatabaseManager.transaction() as (_, cursor):
            for key, val in cleaned.items():
                cursor.execute(
                    """
                    INSERT INTO parametres (cle, valeur)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE valeur = VALUES(valeur)
                    """,
                    (key, val),
                )

        AuditService.log(
            actor,
            "SETTINGS",
            "Paramètres",
            f"Mise à jour de {len(cleaned)} paramètre(s) : {', '.join(cleaned.keys())}.",
        )
        return cls.get_all_settings()
