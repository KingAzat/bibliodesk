"""Service d'authentification, d'inscription et de gestion du profil."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from config import AVATARS_DIR
from database.connection import DatabaseManager
from utils.logger import get_logger
from utils.security import (
    AuthorizationError,
    hash_password,
    is_admin_role,
    require_authenticated,
    verify_password,
)
from utils.validators import (
    ValidationError,
    require_non_empty,
    validate_email,
    validate_matricule,
    validate_password_strength,
    validate_phone,
)

logger = get_logger(__name__)

_SAFE_USER_FIELDS = (
    "id, nom, prenom, identifiant, email, matricule, telephone, role, statut, photo, date_creation"
)


class AuthenticationError(ValueError):
    """Erreur levée lors d'un échec de connexion."""


class AuthService:
    """Opérations d'authentification et de gestion du profil utilisateur."""

    @staticmethod
    def _sanitize_user(row: Optional[dict]) -> Optional[dict]:
        if not row:
            return None
        sanitized = dict(row)
        sanitized.pop("mot_de_passe", None)
        return sanitized

    @classmethod
    def login(cls, identifier: str, password: str) -> dict:
        """Authentifie un utilisateur via email, identifiant ou matricule."""
        ident = require_non_empty(identifier, "Identifiant ou email")
        pwd = require_non_empty(password, "Mot de passe")

        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                f"""
                SELECT {_SAFE_USER_FIELDS}, mot_de_passe
                FROM utilisateurs
                WHERE LOWER(email) = LOWER(%s)
                   OR LOWER(identifiant) = LOWER(%s)
                   OR UPPER(matricule) = UPPER(%s)
                LIMIT 1
                """,
                (ident, ident, ident),
            )
            user = cursor.fetchone()

        if not user or not verify_password(pwd, user.get("mot_de_passe", "")):
            logger.warning("Tentative de connexion échouée pour '%s'.", ident)
            raise AuthenticationError("Identifiant ou mot de passe incorrect.")

        if user.get("statut") != "actif":
            raise AuthenticationError(
                "Ce compte est désactivé. Contactez un administrateur."
            )

        logger.info("Connexion réussie de l'utilisateur id=%s (%s).", user["id"], user["role"])
        sanitized = cls._sanitize_user(user)  # type: ignore[return-value]
        try:
            from services.audit_service import AuditService
            AuditService.log(sanitized, "LOGIN", "Authentification", f"Connexion au système ({sanitized['role']}).")
        except Exception:
            pass
        return sanitized

    @classmethod
    def register_student(
        cls,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: str,
        password: str,
        confirm_password: str,
    ) -> dict:
        """Inscrit un nouvel étudiant (rôle verrouillé à 'etudiant')."""
        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        mat_clean = validate_matricule(matricule)
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=True)
        pwd_clean = validate_password_strength(password)

        if pwd_clean != confirm_password:
            raise ValidationError("Les deux mots de passe ne correspondent pas.")

        pwd_hash = hash_password(pwd_clean)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(email) = LOWER(%s) LIMIT 1",
                (email_clean,),
            )
            if cursor.fetchone():
                raise ValidationError("Cette adresse email est déjà utilisée.")

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE UPPER(matricule) = UPPER(%s) LIMIT 1",
                (mat_clean,),
            )
            if cursor.fetchone():
                raise ValidationError("Ce matricule est déjà enregistré.")

            cursor.execute(
                """
                INSERT INTO utilisateurs
                    (nom, prenom, identifiant, email, matricule, telephone, mot_de_passe, role, statut)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'etudiant', 'actif')
                """,
                (
                    nom_clean,
                    prenom_clean,
                    mat_clean.lower(),
                    email_clean,
                    mat_clean,
                    tel_clean,
                    pwd_hash,
                ),
            )
            new_id = cursor.lastrowid

            cursor.execute(
                f"SELECT {_SAFE_USER_FIELDS} FROM utilisateurs WHERE id = %s",
                (new_id,),
            )
            created = cursor.fetchone()

        logger.info("Nouvel étudiant inscrit id=%s matricule=%s.", new_id, mat_clean)
        return cls._sanitize_user(created)  # type: ignore[return-value]

    @classmethod
    def get_user_by_id(cls, user_id: int) -> Optional[dict]:
        """Retourne un utilisateur sans son mot de passe."""
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                f"SELECT {_SAFE_USER_FIELDS} FROM utilisateurs WHERE id = %s LIMIT 1",
                (user_id,),
            )
            return cls._sanitize_user(cursor.fetchone())

    @classmethod
    def update_profile(
        cls,
        current_user: dict,
        nom: str,
        prenom: str,
        email: str,
        telephone: Optional[str],
        photo_source_path: Optional[str] = None,
    ) -> dict:
        """Met à jour les informations personnelles de l'utilisateur connecté."""
        actor = require_authenticated(current_user)
        user_id = actor["id"]

        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=False)

        saved_photo_rel: Optional[str] = actor.get("photo")
        if photo_source_path:
            src = Path(photo_source_path)
            if not src.exists() or not src.is_file():
                raise ValidationError("Le fichier image sélectionné est introuvable.")
            ext = src.suffix.lower()
            if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
                raise ValidationError("Format d'image non supporté (PNG, JPG ou WEBP).")
            AVATARS_DIR.mkdir(parents=True, exist_ok=True)
            dest = AVATARS_DIR / f"user_{user_id}{ext}"
            shutil.copy2(src, dest)
            saved_photo_rel = str(dest)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                """
                SELECT id FROM utilisateurs
                WHERE LOWER(email) = LOWER(%s) AND id <> %s
                LIMIT 1
                """,
                (email_clean, user_id),
            )
            if cursor.fetchone():
                raise ValidationError("Cette adresse email est déjà utilisée par un autre compte.")

            cursor.execute(
                """
                UPDATE utilisateurs
                SET nom = %s, prenom = %s, email = %s, telephone = %s, photo = %s
                WHERE id = %s
                """,
                (nom_clean, prenom_clean, email_clean, tel_clean, saved_photo_rel, user_id),
            )

            cursor.execute(
                f"SELECT {_SAFE_USER_FIELDS} FROM utilisateurs WHERE id = %s",
                (user_id,),
            )
            updated = cursor.fetchone()

        return cls._sanitize_user(updated)  # type: ignore[return-value]

    @classmethod
    def change_password(
        cls,
        current_user: dict,
        old_password: str,
        new_password: str,
        confirm_password: str,
    ) -> None:
        """Modifie le mot de passe après vérification de l'ancien mot de passe."""
        actor = require_authenticated(current_user)
        user_id = actor["id"]

        old_pwd = require_non_empty(old_password, "Ancien mot de passe")
        new_pwd = validate_password_strength(new_password, "Nouveau mot de passe")
        if new_pwd != confirm_password:
            raise ValidationError("La confirmation du nouveau mot de passe ne correspond pas.")
        if old_pwd == new_pwd:
            raise ValidationError("Le nouveau mot de passe doit être différent de l'ancien.")

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT mot_de_passe FROM utilisateurs WHERE id = %s LIMIT 1",
                (user_id,),
            )
            row = cursor.fetchone()
            if not row or not verify_password(old_pwd, row["mot_de_passe"]):
                raise AuthenticationError("L'ancien mot de passe est incorrect.")

            cursor.execute(
                "UPDATE utilisateurs SET mot_de_passe = %s WHERE id = %s",
                (hash_password(new_pwd), user_id),
            )

        logger.info("Mot de passe modifié pour l'utilisateur id=%s.", user_id)

    @staticmethod
    def ensure_user_can_access_target(current_user: dict, target_user_id: int) -> None:
        """Vérifie qu'un utilisateur accède à ses propres données ou est administrateur."""
        actor = require_authenticated(current_user)
        if actor["id"] != target_user_id and not is_admin_role(actor.get("role")):
            raise AuthorizationError("Accès refusé aux données d'un autre utilisateur.")
