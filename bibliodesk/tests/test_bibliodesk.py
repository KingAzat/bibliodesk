"""Suite complète de tests fonctionnels et de sécurité pour BiblioDesk (MySQL)."""

from __future__ import annotations

import os
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Utiliser une base de test dédiée pour ne pas altérer bibliotheque_db
TEST_DB = "bibliotheque_test_db"
os.environ["BIBLIODESK_DB_NAME"] = TEST_DB

from database.connection import DatabaseManager, get_server_connection  # noqa: E402
from database.init_db import SQL_FILE, _execute_sql_script, seed_initial_admin  # noqa: E402
from services.audit_service import AuditService  # noqa: E402
from services.auth_service import AuthService, AuthenticationError  # noqa: E402
from services.categorie_service import CategorieService, CategoryHasBooksError  # noqa: E402
from services.import_export_service import ImportExportService  # noqa: E402
from services.livre_service import LivreService  # noqa: E402
from services.location_service import LocationService  # noqa: E402
from services.pdf_service import PdfService  # noqa: E402
from services.reservation_service import ReservationService  # noqa: E402
from services.settings_service import SettingsService  # noqa: E402
from services.statistiques_service import StatistiquesService  # noqa: E402
from services.utilisateur_service import UtilisateurService  # noqa: E402
from utils.security import AuthorizationError, verify_password  # noqa: E402
from utils.validators import ValidationError  # noqa: E402


class BiblioDeskTestCase(unittest.TestCase):
    """Tests d'intégration exécutés contre MySQL (bibliotheque_test_db)."""

    @classmethod
    def setUpClass(cls) -> None:
        conn = get_server_connection()
        cur = conn.cursor()
        try:
            cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
            sql = SQL_FILE.read_text(encoding="utf-8")
            sql = sql.replace("bibliotheque_db", TEST_DB)
            _execute_sql_script(cur, sql)
            conn.commit()
        finally:
            cur.close()
            conn.close()
        DatabaseManager.reset_pool()
        seed_initial_admin(
            email="admin.test@bibliodesk.com",
            identifiant="admin_test",
            password="AdminTest@2026",
        )
        cls.admin = AuthService.login("admin_test", "AdminTest@2026")

    @classmethod
    def tearDownClass(cls) -> None:
        DatabaseManager.reset_pool()
        conn = get_server_connection()
        cur = conn.cursor()
        try:
            cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
            conn.commit()
        finally:
            cur.close()
            conn.close()

    def test_01_password_hashing_and_auth(self) -> None:
        with DatabaseManager.get_connection() as (_, cur):
            cur.execute(
                "SELECT mot_de_passe FROM utilisateurs WHERE id = %s", (self.admin["id"],)
            )
            stored_hash = cur.fetchone()["mot_de_passe"]

        self.assertNotEqual(stored_hash, "AdminTest@2026")
        self.assertTrue(stored_hash.startswith("$2"))
        self.assertTrue(verify_password("AdminTest@2026", stored_hash))
        self.assertNotIn("mot_de_passe", self.admin)

        with self.assertRaises(AuthenticationError):
            AuthService.login("admin_test", "MauvaisMotDePasse")

    def test_02_student_registration_and_validation(self) -> None:
        stu = AuthService.register_student(
            nom="Traoré",
            prenom="Moussa",
            matricule="ETUTEST01",
            email="moussa.test@etu.bf",
            telephone="+226 70 11 11 11",
            password="Secret123",
            confirm_password="Secret123",
        )
        self.assertEqual(stu["role"], "etudiant")
        self.assertEqual(stu["matricule"], "ETUTEST01")

        # Connexion par matricule
        logged = AuthService.login("ETUTEST01", "Secret123")
        self.assertEqual(logged["id"], stu["id"])

        # Doublon email
        with self.assertRaises(ValidationError):
            AuthService.register_student(
                "Autre", "Jean", "ETUTEST02", "moussa.test@etu.bf", "70000000", "Secret123", "Secret123"
            )

        # Doublon matricule
        with self.assertRaises(ValidationError):
            AuthService.register_student(
                "Autre", "Jean", "ETUTEST01", "autre@etu.bf", "70000000", "Secret123", "Secret123"
            )

        # Email invalide
        with self.assertRaises(ValidationError):
            AuthService.register_student(
                "Autre", "Jean", "ETUTEST03", "email-invalide", "70000000", "Secret123", "Secret123"
            )

        # Mots de passe différents
        with self.assertRaises(ValidationError):
            AuthService.register_student(
                "Autre", "Jean", "ETUTEST03", "jean@etu.bf", "70000000", "Secret123", "Autre123"
            )

    def test_03_rbac_authorization(self) -> None:
        student = AuthService.login("ETUTEST01", "Secret123")

        with self.assertRaises(AuthorizationError):
            CategorieService.create_category(student, "Pirate", "Interdit")

        with self.assertRaises(AuthorizationError):
            LivreService.create_book(student, "Livre Test", "Auteur", 1, 5)

        with self.assertRaises(AuthorizationError):
            UtilisateurService.list_students(student)

        with self.assertRaises(AuthorizationError):
            UtilisateurService.list_admins(student)

        with self.assertRaises(AuthorizationError):
            LocationService.create_location(student, student["id"], 1)

        with self.assertRaises(AuthorizationError):
            StatistiquesService.get_admin_dashboard_stats(student)

    def test_04_categories_and_reassignment(self) -> None:
        cat1 = CategorieService.create_category(self.admin, "Informatique Test", "Code & Systèmes")
        cat2 = CategorieService.create_category(self.admin, "Sciences Test", "Physique")

        book = LivreService.create_book(
            self.admin,
            titre="Clean Architecture Test",
            auteur="R. Martin",
            categorie_id=cat1["id"],
            quantite_totale=2,
            isbn="978-0134494166",
        )
        self.assertEqual(book["quantite_disponible"], 2)

        # Suppression refusée si livres présents sans réaffectation
        with self.assertRaises(CategoryHasBooksError):
            CategorieService.delete_category(self.admin, cat1["id"])

        # Réaffectation puis suppression réussie
        CategorieService.delete_category(self.admin, cat1["id"], reassign_to_category_id=cat2["id"])
        updated_book = LivreService.get_book(self.admin, book["id"])
        self.assertEqual(updated_book["categorie_id"], cat2["id"])

    def test_05_books_loans_returns_and_overdue_detection(self) -> None:
        cat = CategorieService.create_category(self.admin, "Test Emprunts", "Catégorie test")
        book = LivreService.create_book(
            self.admin,
            titre="Livre Stock 1",
            auteur="Auteur Test",
            categorie_id=cat["id"],
            quantite_totale=1,
            isbn="978-2100000001",
        )
        stu1 = AuthService.login("ETUTEST01", "Secret123")
        stu2 = UtilisateurService.create_student(
            self.admin, "Diallo", "Fatou", "ETUTEST99", "fatou.test@etu.bf", "70222222", "Pass123"
        )

        # Emprunt valide : stock passe de 1 à 0
        loan = LocationService.create_location(
            self.admin,
            utilisateur_id=stu1["id"],
            livre_id=book["id"],
            date_emprunt=date.today() - timedelta(days=20),
            date_retour_prevue=date.today() - timedelta(days=6),
        )
        book_after = LivreService.get_book(self.admin, book["id"])
        self.assertEqual(book_after["quantite_disponible"], 0)

        # Livre indisponible -> emprunt refusé
        with self.assertRaises(ValidationError):
            LocationService.create_location(self.admin, stu2["id"], book["id"])

        # Détection automatique du retard
        listed_stu1 = LocationService.list_locations(stu1)
        self.assertEqual(len(listed_stu1), 1)
        self.assertEqual(listed_stu1[0]["statut"], "en_retard")

        # Isolation étudiant : stu2 ne voit pas l'emprunt de stu1
        listed_stu2 = LocationService.list_locations(stu2)
        self.assertEqual(len(listed_stu2), 0)

        # Impossible de supprimer un livre ayant un emprunt actif
        with self.assertRaises(ValidationError):
            LivreService.delete_book(self.admin, book["id"])

        # Impossible de supprimer un étudiant ayant un emprunt actif
        with self.assertRaises(ValidationError):
            UtilisateurService.delete_student(self.admin, stu1["id"])

        # Retour du livre : stock repasse à 1
        returned = LocationService.return_book(self.admin, loan["id"])
        self.assertEqual(returned["statut"], "retourne")
        book_restored = LivreService.get_book(self.admin, book["id"])
        self.assertEqual(book_restored["quantite_disponible"], 1)

        # Double retour interdit
        with self.assertRaises(ValidationError):
            LocationService.return_book(self.admin, loan["id"])

    def test_06_last_active_admin_protection(self) -> None:
        # Un administrateur ne peut pas supprimer/désactiver le dernier admin actif
        with self.assertRaises(ValidationError):
            UtilisateurService.update_admin(
                self.admin,
                admin_id=self.admin["id"],
                nom="Principal",
                prenom="Admin",
                identifiant="admin_test",
                email="admin.test@bibliodesk.com",
                role="super_admin",
                statut="inactif",
            )

        second = UtilisateurService.create_admin(
            self.admin,
            nom="Second",
            prenom="Admin",
            identifiant="admin2",
            email="admin2@bibliodesk.com",
            password="Admin2@2026",
        )
        # Désactivation autorisée car un autre admin actif existe
        toggled = UtilisateurService.toggle_admin_status(self.admin, second["id"])
        self.assertEqual(toggled["statut"], "inactif")

        # Suppression autorisée car admin principal reste actif
        UtilisateurService.delete_admin(self.admin, second["id"])

    def test_07_profile_and_password_change(self) -> None:
        stu = AuthService.login("ETUTEST01", "Secret123")
        updated = AuthService.update_profile(
            stu,
            nom="Traoré",
            prenom="Moussa Junior",
            email="moussa.test@etu.bf",
            telephone="+226 70 99 99 99",
        )
        self.assertEqual(updated["prenom"], "Moussa Junior")

        AuthService.change_password(updated, "Secret123", "NouveauPass456", "NouveauPass456")
        with self.assertRaises(AuthenticationError):
            AuthService.login("ETUTEST01", "Secret123")
        relogged = AuthService.login("ETUTEST01", "NouveauPass456")
        self.assertEqual(relogged["id"], stu["id"])

    def test_08_reservations_and_conversion(self) -> None:
        cat = CategorieService.create_category(self.admin, "Test Réservations", "Cat")
        book = LivreService.create_book(self.admin, "Livre Réservable", "Auteur R", cat["id"], 2, isbn="978-2100000099")
        stu = AuthService.login("ETUTEST01", "NouveauPass456")

        res = ReservationService.create_reservation(stu, book["id"], notes="Pour mémoire")
        self.assertEqual(res["statut"], "en_attente")

        # Double réservation active refusée
        with self.assertRaises(ValidationError):
            ReservationService.create_reservation(stu, book["id"])

        # Validation + conversion en emprunt actif
        val = ReservationService.validate_reservation(self.admin, res["id"])
        self.assertEqual(val["statut"], "validee")

        loan = ReservationService.convert_to_loan(self.admin, res["id"])
        self.assertEqual(loan["statut"], "en_cours")
        self.assertEqual(LivreService.get_book(self.admin, book["id"])["quantite_disponible"], 1)

    def test_09_quota_and_extension(self) -> None:
        SettingsService.update_settings(self.admin, {"max_emprunts_etudiant": "1", "duree_prolongation_jours": "10"})
        stu = AuthService.login("ETUTEST01", "NouveauPass456")
        books = LivreService.list_books(self.admin, availability="disponible")
        # stu a déjà 1 emprunt actif issu du test 08 -> 2e refusé par quota
        with self.assertRaises(ValidationError):
            LocationService.create_location(self.admin, stu["id"], books[0]["id"])

        # Prolongation +10j
        active_loans = LocationService.list_locations(stu, statut="en_cours")
        self.assertGreaterEqual(len(active_loans), 1)
        old_due = active_loans[0]["date_retour_prevue"]
        extended = LocationService.extend_location(self.admin, active_loans[0]["id"])
        self.assertGreater(extended["date_retour_prevue"], old_due)

        # Restaurer quota par défaut
        SettingsService.update_settings(self.admin, {"max_emprunts_etudiant": "5"})

    def test_10_import_export_and_backup(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            # Modèle Excel -> Lecture -> Auto-mapping -> Prévisualisation -> Import réel
            tpl_xlsx = tmp_p / "modele_livres.xlsx"
            ImportExportService.generate_template("livres", tpl_xlsx)
            headers, rows = ImportExportService.read_tabular_file(tpl_xlsx)
            mapping = ImportExportService.auto_map_columns("livres", headers)
            self.assertIsNotNone(mapping["titre"])
            preview = ImportExportService.preview_import(self.admin, "livres", rows, mapping)
            self.assertEqual(preview["counts"]["new"], 2)
            res = ImportExportService.execute_import(self.admin, "livres", rows, mapping, auto_create_categories=True)
            self.assertEqual(res["created"], 2)

            # Export Excel / CSV / JSON
            out_xlsx = tmp_p / "livres_export.xlsx"
            out_csv = tmp_p / "livres_export.csv"
            out_json = tmp_p / "livres_export.json"
            self.assertGreater(ImportExportService.export_dataset(self.admin, "livres", out_xlsx), 0)
            self.assertGreater(ImportExportService.export_dataset(self.admin, "livres", out_csv), 0)
            self.assertGreater(ImportExportService.export_dataset(self.admin, "livres", out_json), 0)

            # Sauvegarde complète JSON
            bk_path = tmp_p / "backup.json"
            counts = ImportExportService.export_full_backup(self.admin, bk_path)
            self.assertGreater(counts["livres"], 0)
            restored = ImportExportService.restore_full_backup(self.admin, bk_path)
            self.assertEqual(restored["livres"], 0)  # doublons ignorés proprement

    def test_11_pdf_and_audit_logs(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            rep = PdfService.generate_library_report_pdf(self.admin, tmp_p / "rapport.pdf", months=12)
            cat = PdfService.generate_catalog_pdf(self.admin, tmp_p / "catalogue.pdf")
            self.assertTrue(rep.read_bytes().startswith(b"%PDF-"))
            self.assertTrue(cat.read_bytes().startswith(b"%PDF-"))

            loans = LocationService.list_locations(self.admin)
            self.assertGreater(len(loans), 0)
            rec = PdfService.generate_loan_receipt_pdf(self.admin, loans[0]["id"], tmp_p / "recu.pdf")
            self.assertTrue(rec.read_bytes().startswith(b"%PDF-"))

        logs = AuditService.list_logs(self.admin, limit=50)
        self.assertGreater(len(logs), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
