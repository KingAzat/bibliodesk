"""Service de journalisation d'audit des actions sensibles."""

from __future__ import annotations

from typing import Optional

from database.connection import DatabaseManager
from utils.logger import get_logger
from utils.security import require_admin

logger = get_logger(__name__)


class AuditService:
    """Enregistre et interroge l'historique d'audit dans MySQL."""

    @staticmethod
    def log(
        actor: Optional[dict],
        action: str,
        entite: str,
        details: str = "",
    ) -> None:
        """Journalise une opération sans jamais bloquer le flux métier en cas d'échec mineur."""
        try:
            uid = actor.get("id") if actor else None
            uname = (
                f"{actor.get('prenom', '')} {actor.get('nom', '')}".strip()
                if actor
                else "Système"
            ) or "Système"
            safe_details = (details or "")[:490]
            with DatabaseManager.transaction() as (_, cursor):
                cursor.execute(
                    """
                    INSERT INTO audit_logs (utilisateur_id, utilisateur_nom, action, entite, details)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (uid, uname, action.upper()[:40], entite[:60], safe_details),
                )
        except Exception as exc:
            logger.warning("Échec écriture audit_log: %s", exc)

    @staticmethod
    def list_logs(
        current_user: dict,
        search: str = "",
        action: Optional[str] = None,
        entite: Optional[str] = None,
        limit: int = 300,
    ) -> list[dict]:
        """Consulte le journal d'audit (administrateur requis)."""
        require_admin(current_user)
        where = ["1=1"]
        params: list = []

        cleaned = (search or "").strip()
        if cleaned:
            like = f"%{cleaned}%"
            where.append(
                "(utilisateur_nom LIKE %s OR entite LIKE %s OR action LIKE %s OR COALESCE(details, '') LIKE %s)"
            )
            params.extend([like, like, like, like])

        if action:
            where.append("action = %s")
            params.append(action.upper())

        if entite:
            where.append("entite = %s")
            params.append(entite)

        params.append(int(limit))
        sql = f"""
            SELECT id, utilisateur_id, utilisateur_nom, action, entite, details, date_action
            FROM audit_logs
            WHERE {' AND '.join(where)}
            ORDER BY date_action DESC, id DESC
            LIMIT %s
        """
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

    @staticmethod
    def distinct_entities(current_user: dict) -> list[str]:
        require_admin(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute("SELECT DISTINCT entite FROM audit_logs ORDER BY entite ASC")
            return [row["entite"] for row in cursor.fetchall()]
