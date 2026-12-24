"""Configuration centrale et design system AAA de BiblioDesk."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
AVATARS_DIR = ASSETS_DIR / "avatars"
EXPORTS_DIR = BASE_DIR / "exports"
LOGS_DIR = BASE_DIR / "logs"
LOCAL_CONFIG_PATH = BASE_DIR / "config.local.json"

APP_NAME = "BiblioDesk"
APP_SLOGAN = "Gestion intelligente de votre bibliothèque"
APP_SUBTITLE = "Lire • Apprendre • Réussir"
APP_VERSION = "2.0.0"

WINDOW_WIDTH = 1480
WINDOW_HEIGHT = 920
MIN_WINDOW_WIDTH = 1120
MIN_WINDOW_HEIGHT = 700

DEFAULT_LOAN_DAYS = 14
DEFAULT_MAX_LOANS_STUDENT = 5
DEFAULT_EXTENSION_DAYS = 7
DEFAULT_RESERVATION_DAYS = 3
ITEMS_PER_PAGE = 14

# Palette Éditoriale AAA : Bleu Marine Profond, Ivoire Chaud, Émeraude Sauge, Or Bruni
COLORS = {
    # Surfaces sombres & navigation
    "navy": "#0F2740",
    "navy_deep": "#0A1B2E",
    "navy_hover": "#1A3B5E",
    "navy_active": "#214A75",
    "navy_light": "#2C5E8F",
    "navy_tint": "#EAF0F6",
    "sidebar_divider": "#1E3A57",
    "sidebar_text": "#CBD5E1",
    "sidebar_muted": "#7C96B2",
    # Surfaces claires
    "bg": "#F5F4F0",
    "white": "#FFFFFF",
    "surface_alt": "#FAF9F6",
    "surface_hover": "#F1EFE9",
    "surface_input": "#F8FAFC",
    "row_odd": "#F9F8F4",
    "row_selected": "#DFECF8",
    # Bordures
    "border": "#E3E0D7",
    "border_strong": "#CBD5E1",
    # Accents sémantiques
    "sage": "#237364",
    "sage_hover": "#1B5B4F",
    "sage_light": "#E5F3F0",
    "gold": "#C8933A",
    "gold_hover": "#B07E2B",
    "gold_light": "#FBF3E2",
    "gold_text": "#8B5E15",
    "red": "#C64242",
    "red_hover": "#A83333",
    "red_light": "#FCEAEA",
    "blue_info": "#2563A8",
    "blue_info_hover": "#1D4F87",
    "blue_info_light": "#EBF2FA",
    "purple": "#5E4FA2",
    "purple_light": "#F0EDF9",
    # Neutres & typographie
    "gray": "#7B8794",
    "gray_light": "#EEF1F4",
    "gray_hover": "#E2E6EB",
    "text": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
}

FONT_FAMILY = "Segoe UI"


def _load_local_config() -> dict[str, Any]:
    """Charge la configuration locale non versionnée si elle existe."""
    if LOCAL_CONFIG_PATH.exists():
        try:
            with LOCAL_CONFIG_PATH.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    return data
        except (OSError, json.JSONDecodeError):
            pass
    return {}


_LOCAL_CFG = _load_local_config()


def get_db_config(include_database: bool = True) -> dict[str, Any]:
    """Retourne les paramètres de connexion MySQL depuis config.local.json ou l'environnement."""
    cfg: dict[str, Any] = {
        "host": os.environ.get("BIBLIODESK_DB_HOST", _LOCAL_CFG.get("DB_HOST", "localhost")),
        "port": int(os.environ.get("BIBLIODESK_DB_PORT", _LOCAL_CFG.get("DB_PORT", 3306))),
        "user": os.environ.get("BIBLIODESK_DB_USER", _LOCAL_CFG.get("DB_USER", "root")),
        "password": os.environ.get("BIBLIODESK_DB_PASSWORD", _LOCAL_CFG.get("DB_PASSWORD", "")),
        "charset": "utf8mb4",
        "use_unicode": True,
        "autocommit": False,
    }
    if include_database:
        cfg["database"] = os.environ.get(
            "BIBLIODESK_DB_NAME", _LOCAL_CFG.get("DB_NAME", "bibliotheque_db")
        )
    return cfg
