"""Fonctions utilitaires d'affichage, délais et formatage."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional


def format_date_fr(value: Optional[date | datetime | str]) -> str:
    """Formate une date au format français JJ/MM/AAAA."""
    if value is None:
        return "—"
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                value = datetime.strptime(value, fmt)
                break
            except ValueError:
                continue
        else:
            return value
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def format_datetime_fr(value: Optional[datetime | str]) -> str:
    """Formate une date et heure au format français JJ/MM/AAAA HH:MM."""
    if value is None:
        return "—"
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                value = datetime.strptime(value, fmt)
                break
            except ValueError:
                continue
        else:
            return value
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


def format_code(prefix: str, item_id: int) -> str:
    """Formate un identifiant lisible (ex: L001, LOC001, RES001)."""
    return f"{prefix}{item_id:03d}"


def format_short_name(prenom: str, nom: str) -> str:
    """Formate un nom court pour la barre supérieure (ex: Azaria T.)."""
    p = (prenom or "").strip()
    n = (nom or "").strip()
    if p and n:
        return f"{p} {n[0].upper()}."
    return p or n or "Utilisateur"


def role_label(role: str) -> str:
    """Libellé lisible pour un rôle."""
    mapping = {
        "super_admin": "Super Admin",
        "admin": "Administrateur",
        "etudiant": "Étudiant",
    }
    return mapping.get(role, role)


def statut_user_label(statut: str) -> str:
    return "Actif" if statut == "actif" else "Inactif"


def statut_location_label(statut: str) -> str:
    mapping = {
        "en_cours": "En cours",
        "retourne": "Retourné",
        "en_retard": "En retard",
    }
    return mapping.get(statut, statut)


def statut_reservation_label(statut: str) -> str:
    mapping = {
        "en_attente": "En attente",
        "validee": "Validée",
        "annulee": "Annulée",
        "expiree": "Expirée",
        "convertie": "Convertie",
    }
    return mapping.get(statut, statut)


def format_delay_badge(
    due_date: Optional[date | str],
    statut: str,
    return_date: Optional[date | str] = None,
) -> str:
    """Calcule un libellé de délai humain pour les locations."""
    if isinstance(due_date, str):
        try:
            due_date = datetime.strptime(due_date[:10], "%Y-%m-%d").date()
        except ValueError:
            return "—"
    if isinstance(return_date, str):
        try:
            return_date = datetime.strptime(return_date[:10], "%Y-%m-%d").date()
        except ValueError:
            return_date = None

    if statut == "retourne":
        if due_date and return_date and return_date > due_date:
            late_days = (return_date - due_date).days
            return f"Rendu (+{late_days} j)"
        return "Rendu à temps"

    if not due_date:
        return "—"

    delta = (due_date - date.today()).days
    if delta < 0:
        return f"Retard : {abs(delta)} j"
    if delta == 0:
        return "Aujourd'hui"
    if delta == 1:
        return "Demain"
    return f"Dans {delta} j"


def action_audit_label(action: str) -> str:
    mapping = {
        "LOGIN": "Connexion",
        "LOGOUT": "Déconnexion",
        "CREATE": "Création",
        "UPDATE": "Modification",
        "DELETE": "Suppression",
        "LOAN": "Emprunt",
        "RETURN": "Retour",
        "EXTEND": "Prolongation",
        "RESERVE": "Réservation",
        "IMPORT": "Importation",
        "EXPORT": "Exportation",
        "BACKUP": "Sauvegarde",
        "RESTORE": "Restauration",
        "SETTINGS": "Paramètres",
        "INIT": "Initialisation",
    }
    return mapping.get(action, action)


def truncate_text(text: Optional[str], max_len: int = 40) -> str:
    """Tronque proprement un texte trop long pour les tableaux."""
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."
