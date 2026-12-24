"""Service de calcul des statistiques dynamiques directement depuis MySQL."""

from __future__ import annotations

from datetime import date

from database.connection import DatabaseManager
from services.location_service import LocationService
from services.reservation_service import ReservationService
from utils.security import require_admin, require_authenticated

_FR_MONTHS = {
    1: "Jan", 2: "Fév", 3: "Mar", 4: "Avr", 5: "Mai", 6: "Juin",
    7: "Juil", 8: "Août", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Déc",
}


class StatistiquesService:
    """Agrégations SQL paramétrables par période pour les tableaux de bord et rapports PDF."""

    @staticmethod
    def _month_keys(count: int) -> list[tuple[str, str]]:
        today = date.today()
        year, month = today.year, today.month
        result: list[tuple[str, str]] = []
        for _ in range(count):
            ym = f"{year:04d}-{month:02d}"
            label = f"{_FR_MONTHS[month]} {str(year)[2:]}"
            result.append((ym, label))
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        result.reverse()
        return result

    @classmethod
    def get_admin_dashboard_stats(cls, current_user: dict, months: int = 12) -> dict:
        """Calcule KPIs et séries graphiques (months=0 => tout l'historique)."""
        require_admin(current_user)
        LocationService.sync_overdue_statuses()
        ReservationService.sync_expired_reservations()

        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS total_titres,
                    COALESCE(SUM(quantite_totale), 0) AS total_exemplaires,
                    COALESCE(SUM(quantite_disponible), 0) AS livres_disponibles
                FROM livres
                """
            )
            book_kpis = cursor.fetchone()

            cursor.execute(
                "SELECT COUNT(*) AS total_etudiants FROM utilisateurs WHERE role = 'etudiant'"
            )
            student_kpi = cursor.fetchone()

            cursor.execute(
                "SELECT COUNT(*) AS pending FROM reservations WHERE statut = 'en_attente'"
            )
            res_kpi = cursor.fetchone()

            # Filtre période sur les statistiques de locations
            period_sql = ""
            if months and months > 0:
                period_sql = f"WHERE date_emprunt >= DATE_SUB(DATE_FORMAT(CURDATE(), '%Y-%m-01'), INTERVAL {int(months) - 1} MONTH)"

            cursor.execute(
                f"""
                SELECT
                    SUM(CASE WHEN statut = 'en_cours' THEN 1 ELSE 0 END) AS en_cours,
                    SUM(CASE WHEN statut = 'retourne' THEN 1 ELSE 0 END) AS retourne,
                    SUM(CASE WHEN statut = 'en_retard' THEN 1 ELSE 0 END) AS en_retard,
                    COUNT(*) AS total_locations
                FROM locations
                {period_sql}
                """
            )
            loan_kpis = cursor.fetchone()

            # Compteurs globaux temps réel pour KPIs
            cursor.execute(
                """
                SELECT
                    SUM(CASE WHEN statut = 'en_cours' THEN 1 ELSE 0 END) AS live_en_cours,
                    SUM(CASE WHEN statut = 'en_retard' THEN 1 ELSE 0 END) AS live_en_retard,
                    SUM(CASE WHEN DATE_FORMAT(date_emprunt, '%Y-%m') = DATE_FORMAT(CURDATE(), '%Y-%m') THEN 1 ELSE 0 END) AS ce_mois
                FROM locations
                """
            )
            live_kpis = cursor.fetchone()

            # 1. Répartition des livres par catégorie
            cursor.execute(
                """
                SELECT c.nom AS categorie,
                       COUNT(l.id) AS nb_titres,
                       COALESCE(SUM(l.quantite_totale), 0) AS total_exemplaires
                FROM categories c
                LEFT JOIN livres l ON l.categorie_id = c.id
                GROUP BY c.id, c.nom
                HAVING total_exemplaires > 0 OR nb_titres > 0
                ORDER BY total_exemplaires DESC, c.nom ASC
                """
            )
            books_by_category = cursor.fetchall()

            # 2. Évolution mensuelle
            if months and months > 0:
                cursor.execute(
                    f"""
                    SELECT DATE_FORMAT(date_emprunt, '%Y-%m') AS ym, COUNT(*) AS total
                    FROM locations
                    WHERE date_emprunt >= DATE_SUB(DATE_FORMAT(CURDATE(), '%Y-%m-01'), INTERVAL {int(months) - 1} MONTH)
                    GROUP BY ym ORDER BY ym ASC
                    """
                )
                monthly_rows = {row["ym"]: int(row["total"]) for row in cursor.fetchall()}
                monthly_loans = [
                    {"ym": ym, "label": label, "total": monthly_rows.get(ym, 0)}
                    for ym, label in cls._month_keys(int(months))
                ]
            else:
                cursor.execute(
                    """
                    SELECT DATE_FORMAT(date_emprunt, '%Y-%m') AS ym, COUNT(*) AS total
                    FROM locations
                    GROUP BY ym ORDER BY ym ASC
                    """
                )
                monthly_loans = []
                for row in cursor.fetchall():
                    y, m = row["ym"].split("-")
                    monthly_loans.append(
                        {"ym": row["ym"], "label": f"{_FR_MONTHS[int(m)]} {y[2:]}", "total": int(row["total"])}
                    )

            # 3. Top livres les plus empruntés
            top_period = period_sql.replace("date_emprunt", "loc.date_emprunt")
            cursor.execute(
                f"""
                SELECT l.titre, COUNT(loc.id) AS total_emprunts
                FROM locations loc
                INNER JOIN livres l ON l.id = loc.livre_id
                {top_period}
                GROUP BY l.id, l.titre
                ORDER BY total_emprunts DESC, l.titre ASC
                LIMIT 6
                """
            )
            top_borrowed_books = cursor.fetchall()

            # 4. Dernières locations
            cursor.execute(
                """
                SELECT loc.id, loc.date_emprunt, loc.date_retour_prevue,
                       loc.date_retour_effective, loc.statut,
                       u.nom AS etudiant_nom, u.prenom AS etudiant_prenom,
                       u.matricule AS etudiant_matricule,
                       l.titre AS livre_titre
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                ORDER BY loc.date_emprunt DESC, loc.id DESC
                LIMIT 8
                """
            )
            recent_loans = cursor.fetchall()

        total_ex = int(book_kpis["total_exemplaires"] or 0)
        dispo_ex = int(book_kpis["livres_disponibles"] or 0)
        taux_occ = ((total_ex - dispo_ex) / total_ex * 100.0) if total_ex > 0 else 0.0

        return {
            "total_livres": total_ex,
            "total_titres": int(book_kpis["total_titres"] or 0),
            "livres_disponibles": dispo_ex,
            "taux_occupation": taux_occ,
            "total_etudiants": int(student_kpi["total_etudiants"] or 0),
            "reservations_en_attente": int(res_kpi["pending"] or 0),
            "locations_en_cours": int(live_kpis["live_en_cours"] or 0),
            "locations_en_retard": int(live_kpis["live_en_retard"] or 0),
            "emprunts_ce_mois": int(live_kpis["ce_mois"] or 0),
            "locations_retournees": int(loan_kpis["retourne"] or 0),
            "total_locations": int(loan_kpis["total_locations"] or 0),
            "books_by_category": books_by_category,
            "monthly_loans": monthly_loans,
            "top_borrowed_books": top_borrowed_books,
            "loans_by_status": {
                "En cours": int(loan_kpis["en_cours"] or 0),
                "Retournées": int(loan_kpis["retourne"] or 0),
                "En retard": int(loan_kpis["en_retard"] or 0),
            },
            "recent_loans": recent_loans,
        }

    @staticmethod
    def get_student_dashboard_stats(current_user: dict) -> dict:
        actor = require_authenticated(current_user)
        LocationService.sync_overdue_statuses()
        ReservationService.sync_expired_reservations()
        uid = actor["id"]

        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT
                    SUM(CASE WHEN statut IN ('en_cours', 'en_retard') THEN 1 ELSE 0 END) AS emprunts_actifs,
                    SUM(CASE WHEN statut = 'en_retard' THEN 1 ELSE 0 END) AS emprunts_en_retard,
                    SUM(CASE WHEN statut = 'retourne' THEN 1 ELSE 0 END) AS emprunts_retournes,
                    COUNT(*) AS total_emprunts
                FROM locations
                WHERE utilisateur_id = %s
                """,
                (uid,),
            )
            kpis = cursor.fetchone()

            cursor.execute(
                """
                SELECT COUNT(*) AS res_actives
                FROM reservations
                WHERE utilisateur_id = %s AND statut IN ('en_attente', 'validee')
                """,
                (uid,),
            )
            res_cnt = int(cursor.fetchone()["res_actives"] or 0)

            cursor.execute(
                """
                SELECT loc.id, loc.date_emprunt, loc.date_retour_prevue, loc.statut,
                       l.titre AS livre_titre, l.auteur AS livre_auteur
                FROM locations loc
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.utilisateur_id = %s
                  AND loc.statut IN ('en_cours', 'en_retard')
                ORDER BY loc.date_retour_prevue ASC
                """,
                (uid,),
            )
            prochaines_echeances = cursor.fetchall()

            cursor.execute(
                """
                SELECT loc.id, loc.date_emprunt, loc.date_retour_prevue,
                       loc.date_retour_effective, loc.statut,
                       l.titre AS livre_titre, l.auteur AS livre_auteur
                FROM locations loc
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.utilisateur_id = %s
                ORDER BY loc.date_emprunt DESC, loc.id DESC
                LIMIT 10
                """,
                (uid,),
            )
            derniers_emprunts = cursor.fetchall()

        return {
            "emprunts_actifs": int(kpis["emprunts_actifs"] or 0),
            "emprunts_en_retard": int(kpis["emprunts_en_retard"] or 0),
            "emprunts_retournes": int(kpis["emprunts_retournes"] or 0),
            "total_emprunts": int(kpis["total_emprunts"] or 0),
            "reservations_actives": res_cnt,
            "prochaines_echeances": prochaines_echeances,
            "derniers_emprunts": derniers_emprunts,
        }
