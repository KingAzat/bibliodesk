"""Service métier transactionnel de gestion des locations (emprunts, retours, quotas et prolongations)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from database.connection import DatabaseManager
from services.audit_service import AuditService
from services.settings_service import SettingsService
from utils.security import is_admin_role, require_admin, require_authenticated
from utils.validators import ValidationError, parse_date, parse_positive_int


class LocationService:
    """Gestion des emprunts, retours, prolongations, quotas et retards."""

    @staticmethod
    def sync_overdue_statuses() -> int:
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                """
                UPDATE locations
                SET statut = 'en_retard'
                WHERE statut = 'en_cours'
                  AND date_retour_effective IS NULL
                  AND date_retour_prevue < CURDATE()
                """
            )
            return cursor.rowcount

    @staticmethod
    def get_default_loan_days() -> int:
        return SettingsService.get_int("duree_emprunt_jours", 14)

    @staticmethod
    def set_default_loan_days(current_user: dict, days: int | str) -> int:
        parsed = parse_positive_int(days, "Durée d'emprunt (jours)", min_val=1)
        SettingsService.update_settings(current_user, {"duree_emprunt_jours": str(parsed)})
        return parsed

    @classmethod
    def list_locations(
        cls,
        current_user: dict,
        search: str = "",
        statut: Optional[str] = None,
        utilisateur_id: Optional[int] = None,
    ) -> list[dict]:
        actor = require_authenticated(current_user)
        cls.sync_overdue_statuses()

        where = ["1=1"]
        params: list = []

        if not is_admin_role(actor.get("role")):
            where.append("loc.utilisateur_id = %s")
            params.append(actor["id"])
        elif utilisateur_id is not None:
            where.append("loc.utilisateur_id = %s")
            params.append(int(utilisateur_id))

        cleaned = (search or "").strip()
        if cleaned:
            like = f"%{cleaned}%"
            where.append(
                "(u.nom LIKE %s OR u.prenom LIKE %s OR CONCAT(u.prenom, ' ', u.nom) LIKE %s "
                "OR COALESCE(u.matricule, '') LIKE %s OR l.titre LIKE %s "
                "OR CONCAT('LOC', LPAD(loc.id, 3, '0')) LIKE %s)"
            )
            params.extend([like, like, like, like, like, like])

        if statut in {"en_cours", "retourne", "en_retard"}:
            where.append("loc.statut = %s")
            params.append(statut)

        sql = f"""
            SELECT loc.id, loc.utilisateur_id, loc.livre_id,
                   loc.date_emprunt, loc.date_retour_prevue, loc.date_retour_effective,
                   loc.statut,
                   u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                   u.matricule AS etudiant_matricule, u.email AS etudiant_email,
                   l.titre AS livre_titre, l.auteur AS livre_auteur,
                   l.quantite_disponible AS livre_disponible
            FROM locations loc
            INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
            INNER JOIN livres l ON l.id = loc.livre_id
            WHERE {' AND '.join(where)}
            ORDER BY
                CASE loc.statut WHEN 'en_retard' THEN 1 WHEN 'en_cours' THEN 2 ELSE 3 END,
                loc.date_emprunt DESC,
                loc.id DESC
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @classmethod
    def create_location(
        cls,
        current_user: dict,
        utilisateur_id: int,
        livre_id: int,
        date_emprunt: Optional[date | str] = None,
        date_retour_prevue: Optional[date | str] = None,
        enforce_quota: bool = True,
    ) -> dict:
        actor = require_admin(current_user)

        d_emprunt = parse_date(date_emprunt, "Date d'emprunt") if date_emprunt else date.today()
        if date_retour_prevue:
            d_prevue = parse_date(date_retour_prevue, "Date de retour prévue")
        else:
            d_prevue = d_emprunt + timedelta(days=cls.get_default_loan_days())

        if d_prevue < d_emprunt:
            raise ValidationError(
                "La date de retour prévue ne peut pas être antérieure à la date d'emprunt."
            )

        max_quota = SettingsService.get_int("max_emprunts_etudiant", 5)
        initial_status = "en_retard" if d_prevue < date.today() else "en_cours"

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, role, statut, nom, prenom FROM utilisateurs WHERE id = %s LIMIT 1",
                (int(utilisateur_id),),
            )
            student = cursor.fetchone()
            if not student or student["role"] != "etudiant":
                raise ValidationError("L'emprunteur sélectionné doit être un étudiant valide.")
            if student["statut"] != "actif":
                raise ValidationError(
                    f"Le compte de {student['prenom']} {student['nom']} est désactivé."
                )

            if enforce_quota:
                cursor.execute(
                    """
                    SELECT COUNT(*) AS active_cnt FROM locations
                    WHERE utilisateur_id = %s AND statut IN ('en_cours', 'en_retard')
                    """,
                    (int(utilisateur_id),),
                )
                if cursor.fetchone()["active_cnt"] >= max_quota:
                    raise ValidationError(
                        f"Quota d'emprunts atteint : {student['prenom']} {student['nom']} "
                        f"possède déjà {max_quota} emprunt(s) actif(s)."
                    )

            cursor.execute(
                """
                SELECT id, titre, quantite_totale, quantite_disponible
                FROM livres
                WHERE id = %s
                FOR UPDATE
                """,
                (int(livre_id),),
            )
            book = cursor.fetchone()
            if not book:
                raise ValidationError("Livre introuvable.")
            if book["quantite_disponible"] <= 0:
                raise ValidationError(
                    f"Le livre « {book['titre']} » n'est plus disponible en rayon."
                )

            cursor.execute(
                """
                INSERT INTO locations
                    (utilisateur_id, livre_id, date_emprunt, date_retour_prevue, date_retour_effective, statut)
                VALUES (%s, %s, %s, %s, NULL, %s)
                """,
                (int(utilisateur_id), int(livre_id), d_emprunt, d_prevue, initial_status),
            )
            new_id = cursor.lastrowid

            cursor.execute(
                "UPDATE livres SET quantite_disponible = quantite_disponible - 1 WHERE id = %s",
                (int(livre_id),),
            )

            cursor.execute(
                """
                SELECT loc.*, u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                       u.matricule AS etudiant_matricule, l.titre AS livre_titre
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.id = %s
                """,
                (new_id,),
            )
            created = cursor.fetchone()

        AuditService.log(
            actor,
            "LOAN",
            "Location",
            f"Emprunt #{new_id} : « {book['titre']} » par {student['prenom']} {student['nom']}.",
        )
        return created

    @classmethod
    def extend_location(
        cls,
        current_user: dict,
        location_id: int,
        extra_days: Optional[int] = None,
    ) -> dict:
        """Prolonge la date de retour prévue d'un emprunt actif."""
        actor = require_admin(current_user)
        days = int(extra_days) if extra_days else SettingsService.get_int("duree_prolongation_jours", 7)
        if days < 1:
            raise ValidationError("La durée de prolongation doit être d'au moins 1 jour.")

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, date_retour_prevue, statut FROM locations WHERE id = %s FOR UPDATE",
                (location_id,),
            )
            loc = cursor.fetchone()
            if not loc:
                raise ValidationError("Location introuvable.")
            if loc["statut"] == "retourne":
                raise ValidationError("Impossible de prolonger une location déjà retournée.")

            base_date = max(loc["date_retour_prevue"], date.today())
            new_due = base_date + timedelta(days=days)
            new_status = "en_retard" if new_due < date.today() else "en_cours"

            cursor.execute(
                "UPDATE locations SET date_retour_prevue = %s, statut = %s WHERE id = %s",
                (new_due, new_status, location_id),
            )
            cursor.execute(
                """
                SELECT loc.*, u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                       u.matricule AS etudiant_matricule, l.titre AS livre_titre
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.id = %s
                """,
                (location_id,),
            )
            updated = cursor.fetchone()

        AuditService.log(
            actor,
            "EXTEND",
            "Location",
            f"Location #{location_id} prolongée de {days} j (nouvelle échéance : {new_due.strftime('%d/%m/%Y')}).",
        )
        return updated

    @classmethod
    def update_location(
        cls,
        current_user: dict,
        location_id: int,
        date_emprunt: date | str,
        date_retour_prevue: date | str,
    ) -> dict:
        actor = require_admin(current_user)
        d_emprunt = parse_date(date_emprunt, "Date d'emprunt")
        d_prevue = parse_date(date_retour_prevue, "Date de retour prévue")
        if d_prevue < d_emprunt:
            raise ValidationError(
                "La date de retour prévue doit être postérieure ou égale à la date d'emprunt."
            )

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute("SELECT id, statut FROM locations WHERE id = %s FOR UPDATE", (location_id,))
            loc = cursor.fetchone()
            if not loc:
                raise ValidationError("Location introuvable.")
            if loc["statut"] == "retourne":
                raise ValidationError("Impossible de modifier une location déjà retournée.")

            new_status = "en_retard" if d_prevue < date.today() else "en_cours"
            cursor.execute(
                "UPDATE locations SET date_emprunt = %s, date_retour_prevue = %s, statut = %s WHERE id = %s",
                (d_emprunt, d_prevue, new_status, location_id),
            )
            cursor.execute(
                """
                SELECT loc.*, u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                       u.matricule AS etudiant_matricule, l.titre AS livre_titre
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.id = %s
                """,
                (location_id,),
            )
            updated = cursor.fetchone()

        AuditService.log(actor, "UPDATE", "Location", f"Modification des dates de la location #{location_id}.")
        return updated

    @classmethod
    def return_book(
        cls,
        current_user: dict,
        location_id: int,
        date_retour_effective: Optional[date | str] = None,
    ) -> dict:
        actor = require_admin(current_user)
        d_retour = (
            parse_date(date_retour_effective, "Date de retour")
            if date_retour_effective
            else date.today()
        )

        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute(
                "SELECT id, livre_id, date_emprunt, statut FROM locations WHERE id = %s FOR UPDATE",
                (location_id,),
            )
            loc = cursor.fetchone()
            if not loc:
                raise ValidationError("Location introuvable.")
            if loc["statut"] == "retourne":
                raise ValidationError("Ce livre a déjà été retourné.")
            if d_retour < loc["date_emprunt"]:
                raise ValidationError(
                    "La date de retour effective ne peut pas précéder la date d'emprunt."
                )

            cursor.execute(
                "SELECT id, titre, quantite_totale, quantite_disponible FROM livres WHERE id = %s FOR UPDATE",
                (loc["livre_id"],),
            )
            book = cursor.fetchone()
            if not book:
                raise ValidationError("Livre associé introuvable.")

            cursor.execute(
                "UPDATE locations SET date_retour_effective = %s, statut = 'retourne' WHERE id = %s",
                (d_retour, location_id),
            )
            cursor.execute(
                "UPDATE livres SET quantite_disponible = LEAST(quantite_totale, quantite_disponible + 1) WHERE id = %s",
                (loc["livre_id"],),
            )

            cursor.execute(
                """
                SELECT loc.*, u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                       u.matricule AS etudiant_matricule, l.titre AS livre_titre
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.id = %s
                """,
                (location_id,),
            )
            returned = cursor.fetchone()

        AuditService.log(actor, "RETURN", "Location", f"Retour location #{location_id} (« {book['titre']} »).")
        return returned

    @classmethod
    def delete_location(cls, current_user: dict, location_id: int) -> None:
        actor = require_admin(current_user)
        with DatabaseManager.transaction() as (_, cursor):
            cursor.execute("SELECT id, statut FROM locations WHERE id = %s FOR UPDATE", (location_id,))
            loc = cursor.fetchone()
            if not loc:
                raise ValidationError("Location introuvable.")
            if loc["statut"] in {"en_cours", "en_retard"}:
                raise ValidationError(
                    "Impossible de supprimer un emprunt actif : enregistrez d'abord le retour du livre."
                )
            cursor.execute("DELETE FROM locations WHERE id = %s", (location_id,))
        AuditService.log(actor, "DELETE", "Location", f"Suppression archive location #{location_id}.")
