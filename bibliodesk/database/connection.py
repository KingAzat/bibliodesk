"""Gestionnaire de connexions et de transactions MySQL pour BiblioDesk."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector.pooling import MySQLConnectionPool

from config import get_db_config
from utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseError(RuntimeError):
    """Exception encapsulant une erreur technique de base de données."""


class DatabaseManager:
    """Fournit des connexions et des transactions sécurisées vers MySQL."""

    _pool: Optional[MySQLConnectionPool] = None

    @classmethod
    def get_pool(cls) -> MySQLConnectionPool:
        """Initialise paresseusement le pool de connexions MySQL."""
        if cls._pool is None:
            cfg = get_db_config(include_database=True)
            try:
                cls._pool = MySQLConnectionPool(
                    pool_name="bibliodesk_pool",
                    pool_size=6,
                    pool_reset_session=True,
                    **cfg,
                )
            except MySQLError as exc:
                logger.error("Impossible d'initialiser le pool MySQL: %s", exc)
                raise DatabaseError(
                    "Connexion à la base de données MySQL impossible. "
                    "Vérifiez que WAMP / MySQL est démarré et que bibliotheque_db existe."
                ) from exc
        return cls._pool

    @classmethod
    def reset_pool(cls) -> None:
        """Réinitialise le pool (utile après recréation de la base ou en tests)."""
        cls._pool = None

    @classmethod
    @contextmanager
    def get_connection(cls, dictionary: bool = True) -> Iterator[tuple]:
        """Fournit `(conn, cursor)` en lecture simple, fermé automatiquement."""
        conn = None
        cursor = None
        try:
            conn = cls.get_pool().get_connection()
            cursor = conn.cursor(dictionary=dictionary)
            yield conn, cursor
        except MySQLError as exc:
            logger.error("Erreur SQL (lecture): %s", exc)
            raise DatabaseError(f"Erreur de base de données : {exc.msg}") from exc
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except MySQLError:
                    pass
            if conn is not None:
                try:
                    conn.close()
                except MySQLError:
                    pass

    @classmethod
    @contextmanager
    def transaction(cls, dictionary: bool = True) -> Iterator[tuple]:
        """Fournit `(conn, cursor)` dans une transaction atomique (commit/rollback)."""
        conn = None
        cursor = None
        try:
            conn = cls.get_pool().get_connection()
            conn.start_transaction()
            cursor = conn.cursor(dictionary=dictionary)
            yield conn, cursor
            conn.commit()
        except MySQLError as exc:
            if conn is not None:
                try:
                    conn.rollback()
                except MySQLError:
                    pass
            logger.error("Erreur SQL (transaction annulée): %s", exc)
            raise DatabaseError(f"Erreur de base de données : {exc.msg}") from exc
        except Exception:
            if conn is not None:
                try:
                    conn.rollback()
                except MySQLError:
                    pass
            raise
        finally:
            if cursor is not None:
                try:
                    cursor.close()
                except MySQLError:
                    pass
            if conn is not None:
                try:
                    conn.close()
                except MySQLError:
                    pass

    @classmethod
    def test_connection(cls) -> bool:
        """Teste la disponibilité effective de MySQL et de la base bibliotheque_db."""
        try:
            with cls.get_connection(dictionary=False) as (_, cursor):
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return True
        except DatabaseError:
            return False


def get_server_connection() -> mysql.connector.MySQLConnection:
    """Connexion directe au serveur MySQL sans sélectionner de base (pour init_db)."""
    cfg = get_db_config(include_database=False)
    return mysql.connector.connect(**cfg)
