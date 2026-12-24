"""Service métier de gestion des étudiants et des administrateurs."""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.security import (
    AuthorizationError,
    hash_password,
    require_admin,
)
from utils.validators import (
    ValidationError,
    require_non_empty,
    validate_email,
    validate_matricule,
    validate_password_strength,
    validate_phone,
)

_SAFE_USER_COLS = (
    "u.id, u.nom, u.prenom, u.identifiant, u.email, u.matricule, "
    "u.telephone, u.role, u.statut, u.photo, u.date_creation"
)


class UtilisateurService:
    """Opérations CRUD sécurisées pour les étudiants et les administrateurs."""

    # ------------------------------------------------------------------
    # Gestion des étudiants
    # ------------------------------------------------------------------
    @staticmethod
    def list_students(
        current_user: dict, search: str = "", statut: Optional[str] = None
    ) -> list[dict]:
        """Liste les étudiants avec recherche et nombre d'emprunts actifs."""
        require_admin(current_user)
        where = ["u.role = 'etudiant'"]
        params: list = []

        cleaned = (search or "").strip()
        if cleaned:
            like = f"%{cleaned}%"
            where.append(
                "(u.nom LIKE %s OR u.prenom LIKE %s OR COALESCE(u.matricule, '') LIKE %s "
                "OR u.email LIKE %s OR CONCAT(u.prenom, ' ', u.nom) LIKE %s)"
            )
            params.extend([like, like, like, like, like])

        if statut in {"actif", "inactif"}:
            where.append("u.statut = %s")
            params.append(statut)

        sql = f"""
            SELECT {_SAFE_USER_COLS},
                   SUM(CASE WHEN loc.statut IN ('en_cours', 'en_retard') THEN 1 ELSE 0 END) AS emprunts_actifs,
                   COUNT(loc.id) AS total_emprunts
            FROM utilisateurs u
            LEFT JOIN locations loc ON loc.utilisateur_id = u.id
            WHERE {' AND '.join(where)}
            GROUP BY u.id
            ORDER BY u.matricule ASC, u.id ASC
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @staticmethod
    def create_student(
        current_user: dict,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: Optional[str],
        password: str,
        statut: str = "actif",
    ) -> dict:
        """Crée un compte étudiant (administrateur requis)."""
        require_admin(current_user)

        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        mat_clean = validate_matricule(matricule)
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=False)
        pwd_clean = validate_password_strength(password)
        if statut not in {"actif", "inactif"}:
            raise ValidationError("Statut invalide.")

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
                raise ValidationError("Ce matricule est déjà utilisé.")

            cursor.execute(
                """
                INSERT INTO utilisateurs
                    (nom, prenom, identifiant, email, matricule, telephone, mot_de_passe, role, statut)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'etudiant', %s)
                """,
                (
                    nom_clean,
                    prenom_clean,
                    mat_clean.lower(),
                    email_clean,
                    mat_clean,
                    tel_clean,
                    hash_password(pwd_clean),
                    statut,
                ),
            )
            new_id = cursor.lastrowid
            cursor.execute(
                f"SELECT {_SAFE_USER_COLS} FROM utilisateurs u WHERE u.id = %s",
                (new_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def update_student(
        current_user: dict,
        student_id: int,
        nom: str,
        prenom: str,
        matricule: str,
        email: str,
        telephone: Optional[str],
        statut: str = "actif",
        password: Optional[str] = None,
    ) -> dict:
        """Met à jour les informations d'un étudiant."""
        require_admin(current_user)

        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        mat_clean = validate_matricule(matricule)
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=False)
        if statut not in {"actif", "inactif"}:
            raise ValidationError("Statut invalide.")

        pwd_hash = None
        if password and password.strip():
            pwd_hash = hash_password(validate_password_strength(password))

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM utilisateurs WHERE id = %s AND role = 'etudiant' LIMIT 1",
                (student_id,),
            )
            if not cursor.fetchone():
                raise ValidationError("Étudiant introuvable.")

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(email) = LOWER(%s) AND id <> %s LIMIT 1",
                (email_clean, student_id),
            )
            if cursor.fetchone():
                raise ValidationError("Cette adresse email est déjà utilisée.")

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE UPPER(matricule) = UPPER(%s) AND id <> %s LIMIT 1",
                (mat_clean, student_id),
            )
            if cursor.fetchone():
                raise ValidationError("Ce matricule est déjà utilisé.")

            if pwd_hash:
                cursor.execute(
                    """
                    UPDATE utilisateurs
                    SET nom = %s, prenom = %s, matricule = %s, identifiant = %s,
                        email = %s, telephone = %s, statut = %s, mot_de_passe = %s
                    WHERE id = %s
                    """,
                    (
                        nom_clean,
                        prenom_clean,
                        mat_clean,
                        mat_clean.lower(),
                        email_clean,
                        tel_clean,
                        statut,
                        pwd_hash,
                        student_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE utilisateurs
                    SET nom = %s, prenom = %s, matricule = %s, identifiant = %s,
                        email = %s, telephone = %s, statut = %s
                    WHERE id = %s
                    """,
                    (
                        nom_clean,
                        prenom_clean,
                        mat_clean,
                        mat_clean.lower(),
                        email_clean,
                        tel_clean,
                        statut,
                        student_id,
                    ),
                )

            cursor.execute(
                f"SELECT {_SAFE_USER_COLS} FROM utilisateurs u WHERE u.id = %s",
                (student_id,),
            )
            return cursor.fetchone()

    @staticmethod
    def delete_student(current_user: dict, student_id: int) -> None:
        """Supprime un étudiant s'il n'a ni location ouverte ni historique bloquant."""
        require_admin(current_user)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, nom, prenom FROM utilisateurs WHERE id = %s AND role = 'etudiant' FOR UPDATE",
                (student_id,),
            )
            student = cursor.fetchone()
            if not student:
                raise ValidationError("Étudiant introuvable.")

            cursor.execute(
                """
                SELECT COUNT(*) AS open_cnt
                FROM locations
                WHERE utilisateur_id = %s AND statut IN ('en_cours', 'en_retard')
                """,
                (student_id,),
            )
            if cursor.fetchone()["open_cnt"] > 0:
                raise ValidationError(
                    f"Impossible de supprimer {student['prenom']} {student['nom']} : "
                    "des emprunts ne sont pas encore clôturés."
                )

            cursor.execute(
                "SELECT COUNT(*) AS hist_cnt FROM locations WHERE utilisateur_id = %s",
                (student_id,),
            )
            if cursor.fetchone()["hist_cnt"] > 0:
                raise ValidationError(
                    f"Impossible de supprimer {student['prenom']} {student['nom']} car un historique "
                    "d'emprunts existe. Passez son statut à « Inactif » pour préserver l'historique."
                )

            cursor.execute("DELETE FROM utilisateurs WHERE id = %s", (student_id,))

    # ------------------------------------------------------------------
    # Gestion des administrateurs
    # ------------------------------------------------------------------
    @staticmethod
    def list_admins(
        current_user: dict, search: str = "", statut: Optional[str] = None
    ) -> list[dict]:
        """Liste les comptes administrateurs (sans jamais exposer le mot de passe)."""
        require_admin(current_user)
        where = ["u.role IN ('super_admin', 'admin')"]
        params: list = []

        cleaned = (search or "").strip()
        if cleaned:
            like = f"%{cleaned}%"
            where.append(
                "(u.nom LIKE %s OR u.prenom LIKE %s OR u.email LIKE %s "
                "OR COALESCE(u.identifiant, '') LIKE %s)"
            )
            params.extend([like, like, like, like])

        if statut in {"actif", "inactif"}:
            where.append("u.statut = %s")
            params.append(statut)

        sql = f"""
            SELECT {_SAFE_USER_COLS}
            FROM utilisateurs u
            WHERE {' AND '.join(where)}
            ORDER BY FIELD(u.role, 'super_admin', 'admin'), u.id ASC
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @staticmethod
    def _count_other_active_admins(cursor, exclude_id: int) -> int:
        cursor.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM utilisateurs
            WHERE role IN ('super_admin', 'admin') AND statut = 'actif' AND id <> %s
            """,
            (exclude_id,),
        )
        return cursor.fetchone()["cnt"]

    @staticmethod
    def create_admin(
        current_user: dict,
        nom: str,
        prenom: str,
        identifiant: str,
        email: str,
        password: str,
        role: str = "admin",
        telephone: Optional[str] = None,
        statut: str = "actif",
    ) -> dict:
        """Crée un compte administrateur (réservé aux administrateurs)."""
        actor = require_admin(current_user)
        if role not in {"admin", "super_admin"}:
            raise ValidationError("Rôle administrateur invalide.")
        if role == "super_admin" and actor.get("role") != "super_admin":
            raise AuthorizationError(
                "Seul un Super Administrateur peut créer un compte Super Admin."
            )
        if statut not in {"actif", "inactif"}:
            raise ValidationError("Statut invalide.")

        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        ident_clean = require_non_empty(identifiant, "Identifiant").lower()
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=False)
        pwd_clean = validate_password_strength(password)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(email) = LOWER(%s) LIMIT 1",
                (email_clean,),
            )
            if cursor.fetchone():
                raise ValidationError("Cette adresse email est déjà utilisée.")

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(identifiant) = LOWER(%s) LIMIT 1",
                (ident_clean,),
            )
            if cursor.fetchone():
                raise ValidationError("Cet identifiant est déjà utilisé.")

            cursor.execute(
                """
                INSERT INTO utilisateurs
                    (nom, prenom, identifiant, email, telephone, mot_de_passe, role, statut)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    nom_clean,
                    prenom_clean,
                    ident_clean,
                    email_clean,
                    tel_clean,
                    hash_password(pwd_clean),
                    role,
                    statut,
                ),
            )
            new_id = cursor.lastrowid
            cursor.execute(
                f"SELECT {_SAFE_USER_COLS} FROM utilisateurs u WHERE u.id = %s",
                (new_id,),
            )
            return cursor.fetchone()

    @classmethod
    def update_admin(
        cls,
        current_user: dict,
        admin_id: int,
        nom: str,
        prenom: str,
        identifiant: str,
        email: str,
        role: str,
        statut: str,
        telephone: Optional[str] = None,
        password: Optional[str] = None,
    ) -> dict:
        """Modifie un compte administrateur avec garde sur le dernier admin actif."""
        actor = require_admin(current_user)
        if role not in {"admin", "super_admin"}:
            raise ValidationError("Rôle administrateur invalide.")
        if statut not in {"actif", "inactif"}:
            raise ValidationError("Statut invalide.")

        nom_clean = require_non_empty(nom, "Nom")
        prenom_clean = require_non_empty(prenom, "Prénom")
        ident_clean = require_non_empty(identifiant, "Identifiant").lower()
        email_clean = validate_email(email)
        tel_clean = validate_phone(telephone, required=False)
        pwd_hash = (
            hash_password(validate_password_strength(password))
            if password and password.strip()
            else None
        )

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, role, statut FROM utilisateurs WHERE id = %s AND role IN ('super_admin', 'admin') FOR UPDATE",
                (admin_id,),
            )
            target = cursor.fetchone()
            if not target:
                raise ValidationError("Administrateur introuvable.")

            if target["role"] == "super_admin" and actor.get("role") != "super_admin":
                raise AuthorizationError(
                    "Seul un Super Administrateur peut modifier un compte Super Admin."
                )
            if role == "super_admin" and actor.get("role") != "super_admin":
                raise AuthorizationError(
                    "Seul un Super Administrateur peut attribuer le rôle Super Admin."
                )

            if statut == "inactif" and cls._count_other_active_admins(cursor, admin_id) == 0:
                raise ValidationError(
                    "Impossible de désactiver le dernier compte administrateur actif."
                )

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(email) = LOWER(%s) AND id <> %s LIMIT 1",
                (email_clean, admin_id),
            )
            if cursor.fetchone():
                raise ValidationError("Cette adresse email est déjà utilisée.")

            cursor.execute(
                "SELECT id FROM utilisateurs WHERE LOWER(identifiant) = LOWER(%s) AND id <> %s LIMIT 1",
                (ident_clean, admin_id),
            )
            if cursor.fetchone():
                raise ValidationError("Cet identifiant est déjà utilisé.")

            if pwd_hash:
                cursor.execute(
                    """
                    UPDATE utilisateurs
                    SET nom = %s, prenom = %s, identifiant = %s, email = %s,
                        telephone = %s, role = %s, statut = %s, mot_de_passe = %s
                    WHERE id = %s
                    """,
                    (
                        nom_clean,
                        prenom_clean,
                        ident_clean,
                        email_clean,
                        tel_clean,
                        role,
                        statut,
                        pwd_hash,
                        admin_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE utilisateurs
                    SET nom = %s, prenom = %s, identifiant = %s, email = %s,
                        telephone = %s, role = %s, statut = %s
                    WHERE id = %s
                    """,
                    (
                        nom_clean,
                        prenom_clean,
                        ident_clean,
                        email_clean,
                        tel_clean,
                        role,
                        statut,
                        admin_id,
                    ),
                )

            cursor.execute(
                f"SELECT {_SAFE_USER_COLS} FROM utilisateurs u WHERE u.id = %s",
                (admin_id,),
            )
            return cursor.fetchone()

    @classmethod
    def toggle_admin_status(cls, current_user: dict, admin_id: int) -> dict:
        """Active ou désactive un administrateur (hors dernier admin actif)."""
        actor = require_admin(current_user)
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, role, statut FROM utilisateurs WHERE id = %s AND role IN ('super_admin', 'admin') FOR UPDATE",
                (admin_id,),
            )
            target = cursor.fetchone()
            if not target:
                raise ValidationError("Administrateur introuvable.")
            if target["role"] == "super_admin" and actor.get("role") != "super_admin":
                raise AuthorizationError(
                    "Seul un Super Administrateur peut modifier le statut d'un Super Admin."
                )
            new_status = "inactif" if target["statut"] == "actif" else "actif"
            if new_status == "inactif":
                if admin_id == actor["id"]:
                    raise ValidationError("Vous ne pouvez pas désactiver votre propre compte.")
                if cls._count_other_active_admins(cursor, admin_id) == 0:
                    raise ValidationError(
                        "Impossible de désactiver le dernier compte administrateur actif."
                    )

            cursor.execute(
                "UPDATE utilisateurs SET statut = %s WHERE id = %s",
                (new_status, admin_id),
            )
            cursor.execute(
                f"SELECT {_SAFE_USER_COLS} FROM utilisateurs u WHERE u.id = %s",
                (admin_id,),
            )
            return cursor.fetchone()

    @classmethod
    def delete_admin(cls, current_user: dict, admin_id: int) -> None:
        """Supprime un compte administrateur en protégeant le dernier admin actif."""
        actor = require_admin(current_user)
        if actor["id"] == admin_id:
            raise ValidationError("Vous ne pouvez pas supprimer votre propre compte connecté.")

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, role, statut FROM utilisateurs WHERE id = %s AND role IN ('super_admin', 'admin') FOR UPDATE",
                (admin_id,),
            )
            target = cursor.fetchone()
            if not target:
                raise ValidationError("Administrateur introuvable.")

            if target["role"] == "super_admin" and actor.get("role") != "super_admin":
                raise AuthorizationError(
                    "Seul un Super Administrateur peut supprimer un compte Super Admin."
                )

            if cls._count_other_active_admins(cursor, admin_id) == 0:
                raise ValidationError(
                    "Impossible de supprimer le dernier compte administrateur actif."
                )

            cursor.execute("DELETE FROM utilisateurs WHERE id = %s", (admin_id,))
