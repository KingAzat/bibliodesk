"""Service métier de gestion des réservations / demandes d'emprunt."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from database.connection import DatabaseManager
from services.audit_service import AuditService
from services.settings_service import SettingsService
from utils.security import AuthorizationError, is_admin_role, require_admin, require_authenticated
from utils.validators import ValidationError


class ReservationService:
    """Permet aux étudiants de réserver un livre et aux admins de valider/convertir en emprunt."""

    @staticmethod
    def sync_expired_reservations() -> int:
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                """
                UPDATE reservations
                SET statut = 'expiree'
                WHERE statut IN ('en_attente', 'validee')
                  AND date_expiration < CURDATE()
                """
            )
            return cursor.rowcount

    @classmethod
    def list_reservations(
        cls,
        current_user: dict,
        search: str = "",
        statut: Optional[str] = None,
    ) -> list[dict]:
        actor = require_authenticated(current_user)
        cls.sync_expired_reservations()

        where = ["1=1"]
        params: list = []

        if not is_admin_role(actor.get("role")):
            where.append("r.utilisateur_id = %s")
            params.append(actor["id"])

        cleaned = (search or "").strip()
        if cleaned:
            like = f"%{cleaned}%"
            where.append(
                "(u.nom LIKE %s OR u.prenom LIKE %s OR COALESCE(u.matricule, '') LIKE %s "
                "OR l.titre LIKE %s OR CONCAT('RES', LPAD(r.id, 3, '0')) LIKE %s)"
            )
            params.extend([like, like, like, like, like])

        if statut in {"en_attente", "validee", "annulee", "expiree", "convertie"}:
            where.append("r.statut = %s")
            params.append(statut)

        sql = f"""
            SELECT r.id, r.utilisateur_id, r.livre_id, r.date_reservation, r.date_expiration,
                   r.statut, r.notes,
                   u.nom AS etudiant_nom, u.prenom AS etudiant_prenom, u.matricule AS etudiant_matricule,
                   l.titre AS livre_titre, l.auteur AS livre_auteur, l.quantite_disponible AS livre_disponible
            FROM reservations r
            INNER JOIN utilisateurs u ON u.id = r.utilisateur_id
            INNER JOIN livres l ON l.id = r.livre_id
            WHERE {' AND '.join(where)}
            ORDER BY
                CASE r.statut WHEN 'en_attente' THEN 1 WHEN 'validee' THEN 2 ELSE 3 END,
                r.date_reservation DESC,
                r.id DESC
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @classmethod
    def create_reservation(
        cls,
        current_user: dict,
        livre_id: int,
        utilisateur_id: Optional[int] = None,
        notes: str = "",
    ) -> dict:
        actor = require_authenticated(current_user)
        if is_admin_role(actor.get("role")) and utilisateur_id is not None:
            target_uid = int(utilisateur_id)
        else:
            target_uid = actor["id"]

        valid_days = SettingsService.get_int("duree_reservation_jours", 3)
        exp_date = date.today() + timedelta(days=valid_days)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute("SELECT id, titre FROM livres WHERE id = %s LIMIT 1", (int(livre_id),))
            book = cursor.fetchone()
            if not book:
                raise ValidationError("Livre introuvable.")

            cursor.execute(
                "SELECT id, nom, prenom, statut FROM utilisateurs WHERE id = %s LIMIT 1",
                (target_uid,),
            )
            user = cursor.fetchone()
            if not user or user["statut"] != "actif":
                raise ValidationError("Compte utilisateur introuvable ou inactif.")

            cursor.execute(
                """
                SELECT id FROM reservations
                WHERE utilisateur_id = %s AND livre_id = %s AND statut IN ('en_attente', 'validee')
                LIMIT 1
                """,
                (target_uid, int(livre_id)),
            )
            if cursor.fetchone():
                raise ValidationError("Une réservation active existe déjà pour ce livre.")

            cursor.execute(
                """
                INSERT INTO reservations (utilisateur_id, livre_id, date_expiration, statut, notes)
                VALUES (%s, %s, %s, 'en_attente', %s)
                """,
                (target_uid, int(livre_id), exp_date, (notes or "").strip()[:250] or None),
            )
            new_id = cursor.lastrowid
            cursor.execute(
                """
                SELECT r.*, l.titre AS livre_titre, u.nom AS etudiant_nom, u.prenom AS etudiant_prenom
                FROM reservations r
                INNER JOIN livres l ON l.id = r.livre_id
                INNER JOIN utilisateurs u ON u.id = r.utilisateur_id
                WHERE r.id = %s
                """,
                (new_id,),
            )
            created = cursor.fetchone()

        AuditService.log(
            actor,
            "RESERVE",
            "Réservation",
            f"Réservation #{new_id} : « {book['titre']} » pour {user['prenom']} {user['nom']}.",
        )
        return created

    @staticmethod
    def validate_reservation(current_user: dict, reservation_id: int) -> dict:
        actor = require_admin(current_user)
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, statut FROM reservations WHERE id = %s FOR UPDATE", (reservation_id,)
            )
            res = cursor.fetchone()
            if not res:
                raise ValidationError("Réservation introuvable.")
            if res["statut"] != "en_attente":
                raise ValidationError("Seule une réservation en attente peut être validée.")
            cursor.execute(
                "UPDATE reservations SET statut = 'validee' WHERE id = %s",
                (reservation_id,),
            )
            cursor.execute("SELECT * FROM reservations WHERE id = %s", (reservation_id,))
            updated = cursor.fetchone()
        AuditService.log(actor, "UPDATE", "Réservation", f"Réservation #{reservation_id} validée.")
        return updated

    @staticmethod
    def cancel_reservation(current_user: dict, reservation_id: int) -> None:
        actor = require_authenticated(current_user)
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, utilisateur_id, statut FROM reservations WHERE id = %s FOR UPDATE",
                (reservation_id,),
            )
            res = cursor.fetchone()
            if not res:
                raise ValidationError("Réservation introuvable.")
            if not is_admin_role(actor.get("role")) and res["utilisateur_id"] != actor["id"]:
                raise AuthorizationError("Vous ne pouvez annuler que vos propres réservations.")
            if res["statut"] not in {"en_attente", "validee"}:
                raise ValidationError("Cette réservation ne peut plus être annulée.")
            cursor.execute(
                "UPDATE reservations SET statut = 'annulee' WHERE id = %s", (reservation_id,)
            )
        AuditService.log(actor, "UPDATE", "Réservation", f"Réservation #{reservation_id} annulée.")

    @staticmethod
    def convert_to_loan(current_user: dict, reservation_id: int) -> dict:
        """Convertit atomiquement une réservation en location active (stock & quota vérifiés)."""
        actor = require_admin(current_user)
        loan_days = SettingsService.get_int("duree_emprunt_jours", 14)
        max_quota = SettingsService.get_int("max_emprunts_etudiant", 5)
        today = date.today()
        due_date = today + timedelta(days=loan_days)

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, utilisateur_id, livre_id, statut FROM reservations WHERE id = %s FOR UPDATE",
                (reservation_id,),
            )
            res = cursor.fetchone()
            if not res:
                raise ValidationError("Réservation introuvable.")
            if res["statut"] not in {"en_attente", "validee"}:
                raise ValidationError("Seule une réservation active peut être convertie en emprunt.")

            # Quota étudiant
            cursor.execute(
                """
                SELECT COUNT(*) AS cnt FROM locations
                WHERE utilisateur_id = %s AND statut IN ('en_cours', 'en_retard')
                """,
                (res["utilisateur_id"],),
            )
            if cursor.fetchone()["cnt"] >= max_quota:
                raise ValidationError(
                    f"Quota atteint : cet étudiant possède déjà {max_quota} emprunt(s) actif(s)."
                )

            # Stock livre
            cursor.execute(
                "SELECT id, titre, quantite_disponible FROM livres WHERE id = %s FOR UPDATE",
                (res["livre_id"],),
            )
            book = cursor.fetchone()
            if not book or book["quantite_disponible"] <= 0:
                raise ValidationError(
                    f"Le livre « {book['titre'] if book else ''} » n'est pas disponible actuellement."
                )

            cursor.execute(
                """
                INSERT INTO locations
                    (utilisateur_id, livre_id, date_emprunt, date_retour_prevue, date_retour_effective, statut)
                VALUES (%s, %s, %s, %s, NULL, 'en_cours')
                """,
                (res["utilisateur_id"], res["livre_id"], today, due_date),
            )
            loan_id = cursor.lastrowid

            cursor.execute(
                "UPDATE livres SET quantite_disponible = quantite_disponible - 1 WHERE id = %s",
                (res["livre_id"],),
            )
            cursor.execute(
                "UPDATE reservations SET statut = 'convertie' WHERE id = %s",
                (reservation_id,),
            )
            cursor.execute("SELECT * FROM locations WHERE id = %s", (loan_id,))
            loan = cursor.fetchone()

        AuditService.log(
            actor,
            "LOAN",
            "Réservation → Location",
            f"Réservation #{reservation_id} convertie en location #{loan_id} (« {book['titre']} »).",
        )
        return loan
