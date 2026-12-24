"""Fonctions de sécurité : hachage bcrypt et contrôle d'accès par rôle."""

from __future__ import annotations

from typing import Optional

import bcrypt

ADMIN_ROLES = {"super_admin", "admin"}
ALL_ROLES = {"super_admin", "admin", "etudiant"}


class AuthorizationError(PermissionError):
    """Exception levée lorsqu'un utilisateur ne dispose pas des droits requis."""


def hash_password(plain_password: str) -> str:
    """Hache un mot de passe en clair avec bcrypt."""
    if not plain_password:
        raise ValueError("Le mot de passe ne peut pas être vide.")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie la correspondance entre un mot de passe en clair et son empreinte bcrypt."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except ValueError:
        return False


def is_admin_role(role: Optional[str]) -> bool:
    """Indique si un rôle correspond à un administrateur."""
    return (role or "").lower() in ADMIN_ROLES


def require_authenticated(current_user: Optional[dict]) -> dict:
    """Vérifie qu'un utilisateur est connecté et actif."""
    if not current_user:
        raise AuthorizationError("Authentification requise pour effectuer cette action.")
    if current_user.get("statut") != "actif":
        raise AuthorizationError("Ce compte utilisateur est désactivé.")
    return current_user


def require_admin(current_user: Optional[dict]) -> dict:
    """Vérifie que l'utilisateur connecté possède un rôle administrateur."""
    user = require_authenticated(current_user)
    if not is_admin_role(user.get("role")):
        raise AuthorizationError(
            "Accès refusé : cette opération est réservée aux administrateurs."
        )
    return user


def require_super_admin(current_user: Optional[dict]) -> dict:
    """Vérifie que l'utilisateur connecté est Super Admin."""
    user = require_authenticated(current_user)
    if user.get("role") != "super_admin":
        raise AuthorizationError(
            "Accès refusé : cette opération est réservée au Super Administrateur."
        )
    return user
