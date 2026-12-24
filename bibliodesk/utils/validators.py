"""Validateurs de données métier pour BiblioDesk."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[+]?[0-9\s\-().]{6,25}$")
MATRICULE_REGEX = re.compile(r"^[A-Za-z0-9_-]{3,30}$")
ISBN_REGEX = re.compile(r"^[0-9Xx\- ]{10,25}$")


class ValidationError(ValueError):
    """Erreur de validation des entrées utilisateur."""


def require_non_empty(value: Optional[str], field_label: str) -> str:
    """Vérifie qu'une chaîne obligatoire est non vide et retourne la valeur nettoyée."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"Le champ « {field_label} » est obligatoire.")
    return cleaned


def validate_email(email: str) -> str:
    """Valide et normalise une adresse email."""
    cleaned = require_non_empty(email, "Email").lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValidationError("Le format de l'adresse email est invalide.")
    return cleaned


def validate_phone(phone: Optional[str], required: bool = False) -> Optional[str]:
    """Valide un numéro de téléphone."""
    cleaned = (phone or "").strip()
    if not cleaned:
        if required:
            raise ValidationError("Le numéro de téléphone est obligatoire.")
        return None
    if not PHONE_REGEX.match(cleaned):
        raise ValidationError("Le format du numéro de téléphone est invalide.")
    return cleaned


def validate_matricule(matricule: str) -> str:
    """Valide et normalise un matricule étudiant."""
    cleaned = require_non_empty(matricule, "Matricule").upper()
    if not MATRICULE_REGEX.match(cleaned):
        raise ValidationError(
            "Le matricule doit contenir entre 3 et 30 caractères alphanumériques."
        )
    return cleaned


def validate_password_strength(password: str, field_label: str = "Mot de passe") -> str:
    """Vérifie la longueur minimale d'un mot de passe."""
    if not password or len(password) < 6:
        raise ValidationError(
            f"Le {field_label.lower()} doit contenir au moins 6 caractères."
        )
    return password


def validate_isbn(isbn: Optional[str]) -> Optional[str]:
    """Valide un code ISBN optionnel."""
    cleaned = (isbn or "").strip()
    if not cleaned:
        return None
    if not ISBN_REGEX.match(cleaned):
        raise ValidationError("Le format de l'ISBN est invalide (10 à 13 chiffres/tirets).")
    return cleaned.upper()


def parse_positive_int(value: str | int, field_label: str, min_val: int = 1) -> int:
    """Convertit et vérifie un entier positif."""
    try:
        parsed = int(str(value).strip())
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"Le champ « {field_label} » doit être un nombre entier.") from exc
    if parsed < min_val:
        raise ValidationError(
            f"Le champ « {field_label} » doit être supérieur ou égal à {min_val}."
        )
    return parsed


def parse_optional_year(value: Optional[str | int]) -> Optional[int]:
    """Valide une année de publication optionnelle."""
    if value is None or str(value).strip() == "":
        return None
    try:
        year = int(str(value).strip())
    except ValueError as exc:
        raise ValidationError("L'année de publication doit être un nombre entier.") from exc
    current_year = date.today().year + 1
    if year < 1400 or year > current_year:
        raise ValidationError(f"L'année de publication doit être comprise entre 1400 et {current_year}.")
    return year


def parse_date(value: str | date, field_label: str = "Date") -> date:
    """Convertit une chaîne DD/MM/YYYY ou YYYY-MM-DD en objet date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    cleaned = require_non_empty(value, field_label)
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValidationError(
        f"Format de date invalide pour « {field_label} » (attendu JJ/MM/AAAA ou AAAA-MM-JJ)."
    )
