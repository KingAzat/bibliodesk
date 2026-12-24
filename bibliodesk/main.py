"""Point d'entrée principal de BiblioDesk v2.0 (Édition Professionnelle AAA)."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from typing import Optional

import ttkbootstrap as ttkb

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from components.dialogs import ToastNotification, confirm_dialog
from components.icons import IconManager
from components.sidebar import Sidebar
from components.topbar import Topbar
from config import (
    APP_NAME,
    APP_VERSION,
    COLORS,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from controllers.admin_tools_controller import AdminToolsController
from controllers.auth_controller import AuthController
from controllers.categorie_controller import CategorieController
from controllers.livre_controller import LivreController
from controllers.location_controller import LocationController
from controllers.reservation_controller import ReservationController
from controllers.utilisateur_controller import UtilisateurController
from database.connection import DatabaseManager
from database.init_db import ensure_schema_upgrades, initialize_database
from utils.logger import get_logger
from utils.theme import apply_bibliodesk_theme
from views.administrateurs_view import AdministrateursView
from views.audit_view import AuditView
from views.categories_view import CategoriesView
from views.dashboard_view import DashboardView
from views.etudiants_view import EtudiantsView
from views.import_export_view import ImportExportView
from views.livres_view import LivresView
from views.locations_view import LocationsView
from views.login_view import LoginView
from views.parametres_view import ParametresView
from views.profil_view import ProfilView
from views.rapports_view import RapportsView
from views.register_view import RegisterView
from views.reservations_view import ReservationsView
from views.student_dashboard import StudentDashboardView

logger = get_logger(__name__)

ADMIN_NAV_ITEMS = [
    {"section": "Pilotage"},
    {"key": "dashboard", "label": "Tableau de bord", "icon": "nav_home.png"},
    {"key": "rapports", "label": "Rapports & Stats", "icon": "nav_stats.png"},
    {"section": "Gestion"},
    {"key": "livres", "label": "Catalogue livres", "icon": "nav_book.png"},
    {"key": "categories", "label": "Catégories", "icon": "nav_tag.png"},
    {"key": "etudiants", "label": "Étudiants", "icon": "nav_students.png"},
    {"key": "locations", "label": "Locations", "icon": "nav_loans.png"},
    {"key": "reservations", "label": "Réservations", "icon": "nav_reservation.png"},
    {"section": "Outils & Système"},
    {"key": "import_export", "label": "Import / Export", "icon": "nav_exchange.png"},
    {"key": "administrateurs", "label": "Administrateurs", "icon": "nav_admins.png"},
    {"key": "audit", "label": "Journal d'audit", "icon": "nav_audit.png"},
    {"key": "parametres", "label": "Paramètres", "icon": "nav_settings.png"},
    {"key": "profil", "label": "Mon profil", "icon": "nav_profile.png"},
]

STUDENT_NAV_ITEMS = [
    {"section": "Espace étudiant"},
    {"key": "student_dashboard", "label": "Accueil", "icon": "nav_home.png"},
    {"key": "livres", "label": "Catalogue", "icon": "nav_book.png"},
    {"key": "locations", "label": "Mes emprunts", "icon": "nav_loans.png"},
    {"key": "reservations", "label": "Mes réservations", "icon": "nav_reservation.png"},
    {"key": "profil", "label": "Mon profil", "icon": "nav_profile.png"},
]

PAGE_META = {
    "dashboard": ("Tableau de bord", "Vue d'ensemble temps réel de la bibliothèque", "hdr_home.png", True),
    "student_dashboard": ("Mon tableau de bord", "Suivi personnel de vos emprunts et échéances", "hdr_home.png", False),
    "livres": ("Catalogue des livres", "Recherche, disponibilité, emprunts et réservations", "hdr_book.png", False),
    "categories": ("Gestion des catégories", "Organisation des rayons et réaffectation sécurisée", "hdr_tag.png", True),
    "etudiants": ("Liste des étudiants", "Comptes lecteurs, statuts et historiques individuels", "hdr_students.png", True),
    "locations": ("Historique des locations", "Emprunts, prolongations, retours et relances PDF", "hdr_loans.png", False),
    "reservations": ("Réservations", "Demandes d'emprunt et conversion rapide en location", "hdr_reservation.png", False),
    "import_export": ("Import / Export & Sauvegardes", "Migration CSV, Excel, JSON, rapports PDF et archives", "hdr_exchange.png", True),
    "administrateurs": ("Liste des administrateurs", "Gestion sécurisée des droits d'administration", "hdr_admins.png", True),
    "rapports": ("Statistiques et rapports", "Analyse par période et export PDF officiel", "hdr_stats.png", True),
    "audit": ("Journal d'audit", "Traçabilité complète des opérations sensibles", "hdr_audit.png", True),
    "parametres": ("Paramètres", "Durées de prêt, quotas et identité de la bibliothèque", "hdr_settings.png", True),
    "profil": ("Mon profil", "Informations personnelles, photo et mot de passe", "hdr_profile.png", False),
}


class BiblioDeskApp(ttkb.Window):
    """Fenêtre principale BiblioDesk v2.0."""

    def __init__(self) -> None:
        super().__init__(themename="litera")
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.configure(bg=COLORS["bg"])

        apply_bibliodesk_theme(self)
        IconManager.init_assets()
        logo = IconManager.get_logo(width=48)
        if logo is not None:
            self.iconphoto(True, logo)

        self._setup_geometry()

        self.auth_ctrl = AuthController()
        self.livre_ctrl = LivreController(self.auth_ctrl)
        self.cat_ctrl = CategorieController(self.auth_ctrl)
        self.user_ctrl = UtilisateurController(self.auth_ctrl)
        self.loc_ctrl = LocationController(self.auth_ctrl)
        self.res_ctrl = ReservationController(self.auth_ctrl)
        self.tools_ctrl = AdminToolsController(self.auth_ctrl)

        self._root_container = tk.Frame(self, bg=COLORS["bg"])
        self._root_container.pack(fill="both", expand=True)

        self._toast = ToastNotification(self)
        self._sidebar: Optional[Sidebar] = None
        self._topbar: Optional[Topbar] = None
        self._content_area: Optional[tk.Frame] = None
        self._views_cache: dict[str, tk.Frame] = {}
        self._current_route: str = ""

        # Raccourcis clavier globaux
        self.bind_all("<Control-f>", self._shortcut_search)
        self.bind_all("<F5>", self._shortcut_refresh)

        self._ensure_database_ready()
        self.show_login()

    def _setup_geometry(self) -> None:
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(WINDOW_WIDTH, max(MIN_WINDOW_WIDTH, sw - 40))
        h = min(WINDOW_HEIGHT, max(MIN_WINDOW_HEIGHT, sh - 70))
        x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(min(MIN_WINDOW_WIDTH, sw - 20), min(MIN_WINDOW_HEIGHT, sh - 40))

    def _ensure_database_ready(self) -> None:
        try:
            if not DatabaseManager.test_connection():
                initialize_database(seed_demo=True, force_reset=False)
            else:
                ensure_schema_upgrades()
        except Exception as exc:
            logger.error("Erreur au démarrage de la base de données: %s", exc)
            messagebox.showerror(
                "Erreur de connexion MySQL",
                "Impossible de se connecter à MySQL (bibliotheque_db).\n"
                "Vérifiez que WAMP / MySQL est démarré puis relancez l'application.\n\n"
                f"Détail : {exc}",
            )

    def _shortcut_search(self, _e) -> None:
        view = self._views_cache.get(self._current_route)
        if view is not None and hasattr(view, "focus_search"):
            view.focus_search()  # type: ignore[attr-defined]

    def _shortcut_refresh(self, _e) -> None:
        view = self._views_cache.get(self._current_route)
        if view is not None and hasattr(view, "refresh"):
            view.refresh()  # type: ignore[attr-defined]
            self._refresh_sidebar_badges()

    def notify(self, message: str, kind: str = "success") -> None:
        self._toast.show(message, kind=kind)

    def _clear_root(self) -> None:
        self._views_cache.clear()
        self._sidebar = None
        self._topbar = None
        self._content_area = None
        for w in self._root_container.winfo_children():
            w.destroy()

    def show_login(self, banner_message: Optional[str] = None) -> None:
        self._clear_root()
        self._current_route = ""
        self.title(APP_NAME)
        view = LoginView(
            self._root_container,
            auth_controller=self.auth_ctrl,
            on_login_success=self._on_login_success,
            on_go_register=self.show_register,
        )
        view.pack(fill="both", expand=True)
        if banner_message:
            self.notify(banner_message, "success")

    def show_register(self) -> None:
        self._clear_root()
        self._current_route = ""
        self.title(f"{APP_NAME} - Inscription")
        view = RegisterView(
            self._root_container,
            auth_controller=self.auth_ctrl,
            on_register_success=lambda msg: self.show_login(banner_message=msg),
            on_go_login=self.show_login,
        )
        view.pack(fill="both", expand=True)

    def _on_login_success(self, user: dict) -> None:
        self._build_main_shell(user)
        default_route = "dashboard" if self.auth_ctrl.is_admin() else "student_dashboard"
        self.navigate(default_route)
        self._refresh_sidebar_badges()
        self.notify(f"Bienvenue, {user['prenom']} {user['nom']}.", "success")

    def _build_main_shell(self, user: dict) -> None:
        self._clear_root()
        nav_items = ADMIN_NAV_ITEMS if self.auth_ctrl.is_admin() else STUDENT_NAV_ITEMS

        self._sidebar = Sidebar(
            self._root_container,
            items=nav_items,
            on_navigate=self.navigate,
            on_logout=self._handle_logout,
        )
        self._sidebar.pack(side="left", fill="y")

        right_col = tk.Frame(self._root_container, bg=COLORS["bg"])
        right_col.pack(side="left", fill="both", expand=True)

        self._topbar = Topbar(right_col, on_profile_click=lambda: self.navigate("profil"))
        self._topbar.pack(fill="x")
        self._topbar.set_user(user)

        self._content_area = tk.Frame(right_col, bg=COLORS["bg"])
        self._content_area.pack(fill="both", expand=True)

    def _update_badges(self, overdue_cnt: int, pending_res_cnt: int) -> None:
        if self._sidebar is None:
            return
        self._sidebar.set_badge("locations", overdue_cnt, COLORS["red"])
        self._sidebar.set_badge("reservations", pending_res_cnt, COLORS["gold"])

    def _refresh_sidebar_badges(self) -> None:
        if not self.auth_ctrl.is_authenticated() or self._sidebar is None:
            return
        try:
            if self.auth_ctrl.is_admin():
                stats = self.loc_ctrl.get_admin_dashboard_stats(months=1)
                self._update_badges(stats["locations_en_retard"], stats["reservations_en_attente"])
            else:
                stats = self.loc_ctrl.get_student_dashboard_stats()
                self._update_badges(stats["emprunts_en_retard"], stats["reservations_actives"])
        except Exception:
            pass

    def navigate(self, route: str) -> None:
        if not self.auth_ctrl.is_authenticated() or self._content_area is None:
            self.show_login()
            return
        meta = PAGE_META.get(route)
        if not meta:
            return
        title, subtitle, icon_file, admin_only = meta

        if admin_only and not self.auth_ctrl.is_admin():
            self.notify("Accès refusé : section réservée aux administrateurs.", "error")
            return

        self._current_route = route
        page_title = "Mes emprunts" if route == "locations" and not self.auth_ctrl.is_admin() else (
            "Mes réservations" if route == "reservations" and not self.auth_ctrl.is_admin() else title
        )
        self.title(f"{APP_NAME} - {page_title}")
        if self._sidebar:
            self._sidebar.set_active(route)
        if self._topbar:
            self._topbar.set_page(page_title, icon_file, subtitle)

        for w in self._content_area.winfo_children():
            w.pack_forget()

        view = self._views_cache.get(route)
        if view is None:
            view = self._create_view(route)
            self._views_cache[route] = view
        elif hasattr(view, "refresh"):
            view.refresh()  # type: ignore[attr-defined]

        view.pack(fill="both", expand=True)

    def _create_view(self, route: str) -> tk.Frame:
        assert self._content_area is not None
        if route == "dashboard":
            return DashboardView(
                self._content_area, self.loc_ctrl, self.tools_ctrl, self.notify, self.navigate,
                on_badges_update=self._update_badges,
            )
        if route == "student_dashboard":
            return StudentDashboardView(
                self._content_area, self.auth_ctrl, self.loc_ctrl, self.notify, self.navigate,
            )
        if route == "livres":
            return LivresView(
                self._content_area, self.auth_ctrl, self.livre_ctrl, self.cat_ctrl,
                self.loc_ctrl, self.res_ctrl, self.user_ctrl, self.tools_ctrl,
                self.notify, self.navigate, on_data_changed=self._refresh_sidebar_badges,
            )
        if route == "categories":
            return CategoriesView(self._content_area, self.cat_ctrl, self.notify)
        if route == "etudiants":
            return EtudiantsView(self._content_area, self.user_ctrl, self.loc_ctrl, self.tools_ctrl, self.notify)
        if route == "locations":
            return LocationsView(
                self._content_area, self.auth_ctrl, self.loc_ctrl, self.livre_ctrl,
                self.user_ctrl, self.tools_ctrl, self.notify, on_data_changed=self._refresh_sidebar_badges,
            )
        if route == "reservations":
            return ReservationsView(
                self._content_area, self.auth_ctrl, self.res_ctrl, self.livre_ctrl,
                self.user_ctrl, self.notify, on_data_changed=self._refresh_sidebar_badges,
            )
        if route == "import_export":
            return ImportExportView(
                self._content_area, self.tools_ctrl, self.notify, on_data_changed=self._refresh_sidebar_badges,
            )
        if route == "administrateurs":
            return AdministrateursView(self._content_area, self.auth_ctrl, self.user_ctrl, self.notify)
        if route == "rapports":
            return RapportsView(self._content_area, self.loc_ctrl, self.tools_ctrl, self.notify)
        if route == "audit":
            return AuditView(self._content_area, self.tools_ctrl, self.notify)
        if route == "parametres":
            return ParametresView(self._content_area, self.tools_ctrl, self.notify)
        if route == "profil":
            return ProfilView(self._content_area, self.auth_ctrl, self.notify, self._on_profile_updated)
        raise ValueError(f"Route inconnue : {route}")

    def _on_profile_updated(self, user: dict) -> None:
        if self._topbar is not None:
            self._topbar.set_user(user)

    def _handle_logout(self) -> None:
        if confirm_dialog(
            self,
            "Voulez-vous vraiment vous déconnecter de BiblioDesk ?",
            title="Déconnexion",
            confirm_text="Oui",
            cancel_text="Non",
            danger=False,
        ):
            self.auth_ctrl.logout()
            self.show_login("Vous avez été déconnecté.")


def main() -> None:
    app = BiblioDeskApp()
    app.mainloop()


if __name__ == "__main__":
    main()
