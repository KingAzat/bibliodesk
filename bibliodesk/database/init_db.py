"""Initialisation, migration douce et peuplement réaliste (14+ mois) de bibliotheque_db."""

from __future__ import annotations

import argparse
import os
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.connection import DatabaseManager, get_server_connection  # noqa: E402
from utils.logger import get_logger  # noqa: E402
from utils.security import hash_password  # noqa: E402

logger = get_logger(__name__)

SQL_FILE = Path(__file__).resolve().parent / "database.sql"


def _execute_sql_script(cursor, sql_text: str) -> None:
    """Exécute un script SQL multi-instructions."""
    statements: list[str] = []
    current: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current).strip()
            if stmt:
                statements.append(stmt[:-1])
            current = []
    if current:
        stmt = "\n".join(current).strip()
        if stmt:
            statements.append(stmt)

    for stmt in statements:
        cursor.execute(stmt)


def create_schema(force_reset: bool = False) -> None:
    """Crée la base bibliotheque_db et toutes ses tables depuis database.sql."""
    conn = get_server_connection()
    cursor = conn.cursor()
    try:
        if force_reset:
            cursor.execute("DROP DATABASE IF EXISTS bibliotheque_db")
        sql_text = SQL_FILE.read_text(encoding="utf-8")
        _execute_sql_script(cursor, sql_text)
        conn.commit()
    finally:
        cursor.close()
        conn.close()
    DatabaseManager.reset_pool()


def ensure_schema_upgrades() -> None:
    """Migre sans perte une base existante vers le schéma v2 (réservations, audit, paramètres)."""
    with DatabaseManager.transaction() as (_, cursor):
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reservations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                utilisateur_id INT NOT NULL,
                livre_id INT NOT NULL,
                date_reservation DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                date_expiration DATE NOT NULL,
                statut ENUM('en_attente', 'validee', 'annulee', 'expiree', 'convertie') NOT NULL DEFAULT 'en_attente',
                notes VARCHAR(255) NULL,
                CONSTRAINT fk_reservations_utilisateur
                    FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id)
                    ON DELETE RESTRICT ON UPDATE CASCADE,
                CONSTRAINT fk_reservations_livre
                    FOREIGN KEY (livre_id) REFERENCES livres(id)
                    ON DELETE RESTRICT ON UPDATE CASCADE,
                INDEX idx_reservations_statut (statut),
                INDEX idx_reservations_utilisateur (utilisateur_id),
                INDEX idx_reservations_livre (livre_id),
                INDEX idx_reservations_expiration (date_expiration)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                utilisateur_id INT NULL,
                utilisateur_nom VARCHAR(160) NOT NULL,
                action VARCHAR(40) NOT NULL,
                entite VARCHAR(60) NOT NULL,
                details VARCHAR(500) NULL,
                date_action DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_audit_utilisateur
                    FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id)
                    ON DELETE SET NULL ON UPDATE CASCADE,
                INDEX idx_audit_action (action),
                INDEX idx_audit_entite (entite),
                INDEX idx_audit_date (date_action)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
        defaults = [
            ("duree_emprunt_jours", "14"),
            ("max_emprunts_etudiant", "5"),
            ("duree_prolongation_jours", "7"),
            ("duree_reservation_jours", "3"),
            ("nom_bibliotheque", "Bibliothèque Universitaire BiblioDesk"),
            ("email_contact", "contact@bibliodesk.com"),
            ("telephone_contact", "+226 25 00 00 00"),
            ("adresse_bibliotheque", "Ouagadougou, Burkina Faso"),
        ]
        cursor.executemany(
            "INSERT IGNORE INTO parametres (cle, valeur) VALUES (%s, %s)",
            defaults,
        )


def seed_initial_admin(
    email: str = "admin@bibliodesk.com",
    identifiant: str = "admin",
    password: str | None = None,
) -> None:
    """Crée le compte super-administrateur initial s'il n'existe aucun administrateur actif."""
    pwd = password or os.environ.get("BIBLIODESK_INIT_ADMIN_PWD", "Admin@2026")
    with DatabaseManager.transaction() as (_, cursor):
        cursor.execute(
            "SELECT COUNT(*) AS total FROM utilisateurs "
            "WHERE role IN ('super_admin', 'admin') AND statut = 'actif'"
        )
        row = cursor.fetchone()
        if row and row["total"] > 0:
            return
        cursor.execute(
            """
            INSERT INTO utilisateurs
                (nom, prenom, identifiant, email, matricule, telephone, mot_de_passe, role, statut)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'super_admin', 'actif')
            """,
            (
                "Principal",
                "Admin",
                identifiant,
                email,
                "ADM001",
                "+226 70 00 00 01",
                hash_password(pwd),
            ),
        )


def seed_v2_demo_addons() -> None:
    """Ajoute des réservations et entrées d'audit réalistes si ces tables sont vides."""
    today = date.today()
    with DatabaseManager.transaction() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS cnt FROM reservations")
        if cursor.fetchone()["cnt"] == 0:
            cursor.execute(
                "SELECT id, prenom, nom FROM utilisateurs WHERE role = 'etudiant' AND statut = 'actif' ORDER BY id LIMIT 8"
            )
            students = cursor.fetchall()
            cursor.execute("SELECT id, titre FROM livres ORDER BY id LIMIT 10")
            books = cursor.fetchall()
            if len(students) >= 5 and len(books) >= 5:
                sample_res = [
                    (students[0]["id"], books[0]["id"], datetime.now() - timedelta(hours=5), today + timedelta(days=3), "en_attente", "Besoin pour révision d'examen."),
                    (students[1]["id"], books[1]["id"], datetime.now() - timedelta(days=1), today + timedelta(days=2), "validee", "Prêt pour retrait à l'accueil."),
                    (students[2]["id"], books[2]["id"], datetime.now() - timedelta(hours=14), today + timedelta(days=3), "en_attente", "Projet de semestre."),
                    (students[3]["id"], books[4]["id"], datetime.now() - timedelta(days=5), today - timedelta(days=2), "convertie", "Convertie en emprunt actif."),
                    (students[4]["id"], books[3]["id"], datetime.now() - timedelta(days=7), today - timedelta(days=4), "expiree", "Non retirée dans le délai."),
                ]
                cursor.executemany(
                    """
                    INSERT INTO reservations
                        (utilisateur_id, livre_id, date_reservation, date_expiration, statut, notes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    sample_res,
                )

        cursor.execute("SELECT COUNT(*) AS cnt FROM audit_logs")
        if cursor.fetchone()["cnt"] == 0:
            cursor.execute(
                "SELECT id, prenom, nom FROM utilisateurs WHERE role IN ('super_admin', 'admin') ORDER BY id LIMIT 2"
            )
            admins = cursor.fetchall()
            admin_id = admins[0]["id"] if admins else None
            admin_name = f"{admins[0]['prenom']} {admins[0]['nom']}" if admins else "Système"
            admin2_id = admins[1]["id"] if len(admins) > 1 else admin_id
            admin2_name = f"{admins[1]['prenom']} {admins[1]['nom']}" if len(admins) > 1 else admin_name
            sample_logs = [
                (admin_id, admin_name, "INIT", "Base de données", "Initialisation du schéma BiblioDesk v2.0 et migration des tables.", datetime.now() - timedelta(days=30)),
                (admin2_id, admin2_name, "CREATE", "Livre", "Ajout de plusieurs ouvrages d'Informatique et Mathématiques au catalogue.", datetime.now() - timedelta(days=14)),
                (admin2_id, admin2_name, "LOAN", "Location", "Enregistrement de nouveaux emprunts étudiants (durée 14 jours).", datetime.now() - timedelta(days=6)),
                (admin_id, admin_name, "RETURN", "Location", "Validation de retours et mise à jour automatique des stocks.", datetime.now() - timedelta(days=2)),
                (admin_id, admin_name, "SETTINGS", "Paramètres", "Mise à jour des règles de prêt : quota 5 livres, prolongation 7 jours.", datetime.now() - timedelta(hours=18)),
            ]
            cursor.executemany(
                """
                INSERT INTO audit_logs (utilisateur_id, utilisateur_nom, action, entite, details, date_action)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                sample_logs,
            )


def seed_demo_data() -> None:
    """Peuple la base avec un jeu de données complet couvrant plus d'un an d'activité."""
    with DatabaseManager.get_connection() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS cnt FROM categories")
        if cursor.fetchone()["cnt"] > 0:
            return

    today = date.today()
    rng = random.Random(20261215)

    admin_pwd_hash = hash_password(os.environ.get("BIBLIODESK_INIT_ADMIN_PWD", "Admin@2026"))
    staff_pwd_hash = hash_password("Azaria@2026")
    student_pwd_hash = hash_password("Etudiant@2026")

    categories_data = [
        ("Informatique", "Programmation, génie logiciel, réseaux, bases de données et cybersécurité."),
        ("Sciences", "Physique, biologie, chimie et sciences de l'ingénieur."),
        ("Littérature", "Romans classiques et contemporains, essais littéraires et poésie."),
        ("Philosophie", "Philosophie générale, éthique, logique et pensée contemporaine."),
        ("Mathématiques", "Algèbre, analyse, probabilités, statistiques et mathématiques appliquées."),
        ("Économie", "Macroéconomie, gestion financière, entrepreneuriat et management."),
        ("Histoire", "Histoire africaine, histoire mondiale et civilisations."),
    ]

    books_data = [
        ("978-0132350884", "Clean Code", "Robert C. Martin", "Prentice Hall", "Informatique", 2008,
         "Guide de référence sur l'art d'écrire du code propre, lisible et maintenable.", 10),
        ("978-1449355739", "Python pour tous", "Mark Lutz", "O'Reilly Media", "Informatique", 2019,
         "Introduction complète et approfondie au langage Python pour les étudiants et développeurs.", 14),
        ("978-0132126953", "Réseaux Informatiques", "Andrew S. Tanenbaum", "Pearson", "Informatique", 2021,
         "Architecture des réseaux, protocoles TCP/IP, routage et sécurité réseau.", 12),
        ("978-0201633610", "Design Patterns", "Erich Gamma, Richard Helm", "Addison-Wesley", "Informatique", 2015,
         "Catalogue des patrons de conception orientés objet indispensables.", 7),
        ("978-0262046305", "Introduction aux Algorithmes", "Thomas H. Cormen", "MIT Press", "Informatique", 2022,
         "Référence académique sur les structures de données et l'algorithmique.", 9),
        ("978-2100823451", "Bases de données relationnelles et SQL", "Jean-Luc Hainaut", "Dunod", "Informatique", 2020,
         "Modélisation Merise, normalisation, requêtes SQL avancées et transactions.", 11),
        ("978-1492032649", "Apprentissage Automatique Pratique", "Aurélien Géron", "O'Reilly Media", "Informatique", 2022,
         "Apprentissage supervisé et profond avec Python et Scikit-Learn.", 6),
        ("978-2212679502", "Architecture Logicielle Propre", "Robert C. Martin", "Eyrolles", "Informatique", 2019,
         "Principes SOLID, séparation des couches et conception modulaire.", 8),
        ("978-2409031120", "Sécurité Informatique et Cryptographie", "Laurent Bloch", "ENI", "Informatique", 2021,
         "Fondements de la sécurité applicative, chiffrement et authentification.", 6),
        ("978-2100801121", "Physique Générale : Mécanique", "Eugène Hecht", "De Boeck", "Sciences", 2018,
         "Cours complet de mécanique classique avec exercices corrigés.", 9),
        ("978-2807321540", "Biologie Moléculaire de la Cellule", "Bruce Alberts", "Lavoisier", "Sciences", 2020,
         "Ouvrage de référence en biologie cellulaire et génétique.", 7),
        ("978-2100789412", "Chimie Organique Fondamentale", "Paula Y. Bruice", "Pearson", "Sciences", 2019,
         "Mécanismes réactionnels et synthèse organique pour le premier cycle.", 8),
        ("978-2759824501", "Thermodynamique et Physique Statistique", "Bernard Diu", "Hermann", "Sciences", 2017,
         "Principes de la thermodynamique et applications scientifiques.", 5),
        ("978-2100812400", "Électromagnétisme et Optique", "J. Pérez", "Dunod", "Sciences", 2021,
         "Équations de Maxwell, propagation des ondes et optique physique.", 6),
        ("978-2070612758", "Le Petit Prince", "Antoine de Saint-Exupéry", "Gallimard", "Littérature", 1943,
         "Conte philosophique et poétique universel sur l'amitié et le sens de la vie.", 8),
        ("978-2253006329", "L'Étranger", "Albert Camus", "Gallimard", "Littérature", 1942,
         "Roman majeur du XXe siècle explorant l'absurde et la condition humaine.", 7),
        ("978-2708705623", "Une si longue lettre", "Mariama Bâ", "Les Nouvelles Éditions Africaines", "Littérature", 1979,
         "Roman épistolaire emblématique de la littérature africaine francophone.", 9),
        ("978-2253096337", "Les Soleils des Indépendances", "Ahmadou Kourouma", "Seuil", "Littérature", 1970,
         "Œuvre majeure de la littérature africaine sur les mutations postcoloniales.", 6),
        ("978-2070360024", "Les Misérables (Tome 1)", "Victor Hugo", "Gallimard", "Littérature", 1862,
         "Fresque sociale et humaniste du XIXe siècle.", 5),
        ("978-2290349120", "L'Enfant noir", "Camara Laye", "Pocket", "Littérature", 1953,
         "Récit autobiographique poétique de l'enfance en Guinée.", 8),
        ("978-2253083849", "La vie est belle", "Khalil Gibran", "Albin Michel", "Philosophie", 1998,
         "Recueil de réflexions poétiques et philosophiques sur l'existence.", 9),
        ("978-2081218109", "Éthique à Nicomaque", "Aristote", "Flammarion", "Philosophie", 2004,
         "Traité fondateur de la philosophie morale et du bonheur.", 6),
        ("978-2070323777", "Discours de la méthode", "René Descartes", "Gallimard", "Philosophie", 1637,
         "Texte fondateur de la méthode scientifique et du rationalisme moderne.", 7),
        ("978-2130589123", "Essai sur la philosophie africaine", "Paulin Hountondji", "Présence Africaine", "Philosophie", 2013,
         "Analyse critique des traditions et enjeux philosophiques contemporains.", 5),
        ("978-2100809103", "Algèbre Linéaire et Applications", "David C. Lay", "Pearson", "Mathématiques", 2020,
         "Espaces vectoriels, matrices, valeurs propres et applications numériques.", 10),
        ("978-2100793211", "Analyse Mathématique L1-L2", "Jean-Pierre Ramis", "Dunod", "Mathématiques", 2019,
         "Suites, séries, calcul différentiel et intégral rigoureux.", 8),
        ("978-2743021450", "Probabilités et Statistiques pour l'Ingénieur", "Sheldon M. Ross", "PPUR", "Mathématiques", 2021,
         "Lois de probabilité, estimation, tests d'hypothèses et régression.", 9),
        ("978-2100831203", "Mathématiques Discrètes", "Kenneth H. Rosen", "Chenelière", "Mathématiques", 2020,
         "Logique, combinatoire, théorie des graphes et arithmétique modulaire.", 7),
        ("978-2326002418", "Principes d'Économie Moderne", "N. Gregory Mankiw", "De Boeck", "Économie", 2022,
         "Microéconomie, macroéconomie et politiques publiques contemporaines.", 8),
        ("978-2100818921", "Gestion Financière d'Entreprise", "Jonathan Berk, Peter DeMarzo", "Pearson", "Économie", 2021,
         "Analyse financière, évaluation d'actifs et choix d'investissement.", 6),
        ("978-2744067204", "Management Stratégique", "Gerry Johnson", "Pearson", "Économie", 2020,
         "Stratégie d'entreprise, innovation et gouvernance des organisations.", 5),
        ("978-2845869127", "Histoire Générale de l'Afrique (Abrégée)", "Joseph Ki-Zerbo", "Présence Africaine", "Histoire", 2010,
         "Synthèse historique majeure des civilisations africaines.", 8),
        ("978-2021398427", "Histoire Contemporaine du XXe Siècle", "Serge Berstein", "Seuil", "Histoire", 2018,
         "Grands bouleversements géopolitiques et sociaux contemporains.", 6),
        ("978-2213712451", "Brève histoire du monde", "Ernst H. Gombrich", "Hazan", "Histoire", 2016,
         "Panorama clair et accessible de l'histoire des civilisations.", 5),
    ]

    admins_data = [
        ("Principal", "Admin", "admin", "admin@bibliodesk.com", "ADM001", "+226 70 00 00 01", admin_pwd_hash, "super_admin", "actif", 430),
        ("Tiendrebeogo", "Azaria", "azaria", "azaria@bibliodesk.com", "ADM002", "+226 70 12 34 56", staff_pwd_hash, "admin", "actif", 410),
        ("Kaboré", "Nadine", "nadine.k", "nadine.kabore@bibliodesk.com", "ADM003", "+226 76 45 12 89", staff_pwd_hash, "admin", "actif", 260),
    ]

    students_data = [
        ("Sawadogo", "Issa", "ETU001", "issa@gmail.com", "+226 70 11 22 33", "actif", 425),
        ("Diallo", "Aminata", "ETU002", "aminata@gmail.com", "+226 71 22 33 44", "actif", 420),
        ("Ouédraogo", "Mariam", "ETU003", "mariam@gmail.com", "+226 72 33 44 55", "actif", 415),
        ("Traoré", "Karim", "ETU004", "karim@gmail.com", "+226 73 44 55 66", "actif", 408),
        ("Compaoré", "Salif", "ETU005", "salif.compaore@etu.bf", "+226 74 55 66 77", "actif", 398),
        ("Zongo", "Fatimata", "ETU006", "fatimata.zongo@etu.bf", "+226 75 66 77 88", "actif", 389),
        ("Kaboré", "Moussa", "ETU007", "moussa.kabore@etu.bf", "+226 76 77 88 99", "actif", 375),
        ("Sanogo", "Aïssatou", "ETU008", "aissatou.sanogo@etu.bf", "+226 77 88 99 00", "actif", 365),
        ("Tapsoba", "Jean-Baptiste", "ETU009", "jb.tapsoba@etu.bf", "+226 78 12 23 34", "actif", 352),
        ("Nikiéma", "Clarisse", "ETU010", "clarisse.nikiema@etu.bf", "+226 70 23 34 45", "actif", 340),
        ("Bamba", "Seydou", "ETU011", "seydou.bamba@etu.bf", "+226 71 34 45 56", "actif", 325),
        ("Kouyaté", "Ramatou", "ETU012", "ramatou.kouyate@etu.bf", "+226 72 45 56 67", "actif", 312),
        ("Yé", "Rodrigue", "ETU013", "rodrigue.ye@etu.bf", "+226 73 56 67 78", "actif", 295),
        ("Sankara", "Béatrice", "ETU014", "beatrice.sankara@etu.bf", "+226 74 67 78 89", "actif", 280),
        ("Ouattara", "Ibrahim", "ETU015", "ibrahim.ouattara@etu.bf", "+226 75 78 89 90", "actif", 260),
        ("Ilboudo", "Kadiatou", "ETU016", "kadiatou.ilboudo@etu.bf", "+226 76 89 90 01", "actif", 242),
        ("Somé", "Éric", "ETU017", "eric.some@etu.bf", "+226 77 90 01 12", "actif", 220),
        ("Coulibaly", "Maimouna", "ETU018", "maimouna.coulibaly@etu.bf", "+226 78 01 12 23", "actif", 198),
        ("Barro", "Ousmane", "ETU019", "ousmane.barro@etu.bf", "+226 70 98 87 76", "actif", 175),
        ("Dabiré", "Chantal", "ETU020", "chantal.dabire@etu.bf", "+226 71 87 76 65", "actif", 150),
        ("Guira", "Abdoulaye", "ETU021", "abdoulaye.guira@etu.bf", "+226 72 76 65 54", "actif", 125),
        ("Kienou", "Sylvie", "ETU022", "sylvie.kienou@etu.bf", "+226 73 65 54 43", "actif", 98),
        ("Tiemtoré", "Franck", "ETU023", "franck.tiemtore@etu.bf", "+226 74 54 43 32", "actif", 72),
        ("Bazié", "Aline", "ETU024", "aline.bazie@etu.bf", "+226 75 43 32 21", "inactif", 210),
        ("Konzé", "Harouna", "ETU025", "harouna.konze@etu.bf", "+226 76 32 21 10", "actif", 45),
        ("Zoungrana", "Pascaline", "ETU026", "pascaline.zoungrana@etu.bf", "+226 77 21 10 09", "actif", 19),
    ]

    with DatabaseManager.transaction() as (_, cursor):
        cat_map: dict[str, int] = {}
        for nom, desc in categories_data:
            cursor.execute("INSERT INTO categories (nom, description) VALUES (%s, %s)", (nom, desc))
            cat_map[nom] = cursor.lastrowid

        book_records: list[dict] = []
        for idx, (isbn, titre, auteur, editeur, cat_nom, annee, desc, qte) in enumerate(books_data):
            added_dt = datetime.combine(
                today - timedelta(days=430 - idx * 7 if idx * 7 < 400 else 20),
                datetime.min.time(),
            )
            cursor.execute(
                """
                INSERT INTO livres
                    (isbn, titre, auteur, editeur, categorie_id, annee_publication,
                     description, quantite_totale, quantite_disponible, date_ajout)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (isbn, titre, auteur, editeur, cat_map[cat_nom], annee, desc, qte, qte, added_dt),
            )
            book_records.append(
                {"id": cursor.lastrowid, "titre": titre, "cat": cat_nom, "qte_totale": qte, "actifs": 0}
            )

        for nom, prenom, ident, email, mat, tel, pwd_h, role, statut, days_ago in admins_data:
            created_dt = datetime.combine(today - timedelta(days=days_ago), datetime.min.time())
            cursor.execute(
                """
                INSERT INTO utilisateurs
                    (nom, prenom, identifiant, email, matricule, telephone,
                     mot_de_passe, role, statut, date_creation)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (nom, prenom, ident, email, mat, tel, pwd_h, role, statut, created_dt),
            )

        student_records: list[dict] = []
        for nom, prenom, mat, email, tel, statut, days_ago in students_data:
            created_dt = datetime.combine(today - timedelta(days=days_ago), datetime.min.time())
            cursor.execute(
                """
                INSERT INTO utilisateurs
                    (nom, prenom, identifiant, email, matricule, telephone,
                     mot_de_passe, role, statut, date_creation)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'etudiant', %s, %s)
                """,
                (nom, prenom, mat.lower(), email, mat, tel, student_pwd_hash, statut, created_dt),
            )
            student_records.append(
                {"id": cursor.lastrowid, "matricule": mat, "statut": statut, "joined": today - timedelta(days=days_ago)}
            )

        active_students = [s for s in student_records if s["statut"] == "actif"]
        book_weights = []
        for b in book_records:
            if b["titre"] in {"Clean Code", "Python pour tous", "Le Petit Prince", "Réseaux Informatiques", "La vie est belle"}:
                book_weights.append(5)
            elif b["cat"] == "Informatique":
                book_weights.append(3)
            elif b["cat"] in {"Sciences", "Littérature", "Mathématiques"}:
                book_weights.append(2)
            else:
                book_weights.append(1)

        loans_to_insert: list[tuple] = []
        for days_back in range(420, 14, -2):
            borrow_date = today - timedelta(days=days_back)
            month = borrow_date.month
            count_for_day = 2 if month in (3, 4, 5, 10, 11, 12) and rng.random() < 0.48 else (1 if rng.random() < 0.78 else 0)
            for _ in range(count_for_day):
                eligible_students = [s for s in student_records if s["joined"] <= borrow_date] or active_students[:4]
                student = rng.choice(eligible_students)
                book = rng.choices(book_records, weights=book_weights, k=1)[0]
                due_date = borrow_date + timedelta(days=14)
                actual_delta = rng.randint(4, 17)
                return_date = min(today - timedelta(days=1), borrow_date + timedelta(days=actual_delta))
                if return_date < borrow_date:
                    return_date = borrow_date
                loans_to_insert.append((student["id"], book["id"], borrow_date, due_date, return_date, "retourne"))

        for i in range(26):
            student = active_students[i % len(active_students)]
            candidates = [b for b in book_records if b["actifs"] < b["qte_totale"] - 1]
            if not candidates:
                break
            book = rng.choices(candidates, weights=[book_weights[book_records.index(b)] for b in candidates], k=1)[0]
            borrow_date = today - timedelta(days=rng.randint(1, 12))
            due_date = borrow_date + timedelta(days=14)
            if due_date < today:
                due_date = today + timedelta(days=rng.randint(2, 10))
            loans_to_insert.append((student["id"], book["id"], borrow_date, due_date, None, "en_cours"))
            book["actifs"] += 1

        for i in range(9):
            student = active_students[(i * 2 + 1) % len(active_students)]
            candidates = [b for b in book_records if b["actifs"] < b["qte_totale"]]
            if not candidates:
                break
            book = rng.choice(candidates)
            days_borrowed = rng.randint(18, 42)
            borrow_date = today - timedelta(days=days_borrowed)
            due_date = borrow_date + timedelta(days=14)
            loans_to_insert.append((student["id"], book["id"], borrow_date, due_date, None, "en_retard"))
            book["actifs"] += 1

        cursor.executemany(
            """
            INSERT INTO locations
                (utilisateur_id, livre_id, date_emprunt, date_retour_prevue, date_retour_effective, statut)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            loans_to_insert,
        )
        for b in book_records:
            dispo = max(0, b["qte_totale"] - b["actifs"])
            cursor.execute("UPDATE livres SET quantite_disponible = %s WHERE id = %s", (dispo, b["id"]))


def initialize_database(seed_demo: bool = True, force_reset: bool = False) -> None:
    """Initialise le schéma, applique les migrations douces et peuple si nécessaire."""
    create_schema(force_reset=force_reset)
    ensure_schema_upgrades()
    if seed_demo:
        seed_demo_data()
        seed_v2_demo_addons()
    seed_initial_admin()
    logger.info("Base de données bibliotheque_db initialisée (schéma v2).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialisation et migration de la base BiblioDesk")
    parser.add_argument("--reset", action="store_true", help="Recrée la base depuis zéro")
    parser.add_argument("--no-seed", action="store_true", help="Ne pas insérer les données de démo")
    args = parser.parse_args()

    initialize_database(seed_demo=not args.no_seed, force_reset=args.reset)
    print("Base de données bibliotheque_db prête (v2.0).")


if __name__ == "__main__":
    main()
