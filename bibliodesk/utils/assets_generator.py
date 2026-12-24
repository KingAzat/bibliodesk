"""Générateur d'actifs graphiques vectoriels AAA (logo et icônes PNG) avec Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from config import ASSETS_DIR, COLORS, ICONS_DIR


def _hex_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def generate_logo(path: Path, size: int = 180) -> None:
    """Dessine le logo officiel BiblioDesk (livre ouvert bleu marine + signet doré)."""
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    navy = _hex_rgba(COLORS["navy"])
    navy2 = _hex_rgba(COLORS["navy_active"])
    gold = _hex_rgba(COLORS["gold"])
    white = (255, 255, 255, 255)

    # Halo doux circulaire de fond optionnel uniquement sur grand logo ? Non, sobre et transparent.
    # Couverture extérieure
    d.polygon(
        [
            (s * 0.08, s * 0.30),
            (s * 0.50, s * 0.40),
            (s * 0.92, s * 0.30),
            (s * 0.87, s * 0.81),
            (s * 0.50, s * 0.90),
            (s * 0.13, s * 0.81),
        ],
        fill=navy,
    )
    # Pages intérieures
    d.polygon(
        [
            (s * 0.15, s * 0.21),
            (s * 0.48, s * 0.32),
            (s * 0.48, s * 0.78),
            (s * 0.16, s * 0.70),
        ],
        fill=navy2,
        outline=white,
        width=max(2, int(s * 0.025)),
    )
    d.polygon(
        [
            (s * 0.85, s * 0.21),
            (s * 0.52, s * 0.32),
            (s * 0.52, s * 0.78),
            (s * 0.84, s * 0.70),
        ],
        fill=navy2,
        outline=white,
        width=max(2, int(s * 0.025)),
    )
    for frac in (0.34, 0.47, 0.60):
        y_l = s * (0.20 + frac * 0.55)
        d.line(
            [(s * 0.22, y_l), (s * 0.42, y_l + s * 0.045)],
            fill=(255, 255, 255, 200),
            width=max(2, int(s * 0.018)),
        )
    # Signet doré
    d.polygon(
        [
            (s * 0.56, s * 0.23),
            (s * 0.76, s * 0.12),
            (s * 0.76, s * 0.57),
            (s * 0.66, s * 0.47),
            (s * 0.56, s * 0.57),
        ],
        fill=gold,
    )
    # Tranche dorée subtile sous la reliure
    d.ellipse([s * 0.46, s * 0.77, s * 0.54, s * 0.85], fill=gold)

    out = img.resize((size, size), Image.Resampling.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, "PNG")


def _draw_icon(name: str, color_hex: str, size: int = 24) -> Image.Image:
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = _hex_rgba(color_hex)
    w = max(2, int(s * 0.09))

    if name == "home":
        d.polygon([(s * 0.5, s * 0.14), (s * 0.13, s * 0.48), (s * 0.87, s * 0.48)], fill=c)
        d.rectangle([s * 0.23, s * 0.46, s * 0.77, s * 0.86], fill=c)
        d.rectangle([s * 0.43, s * 0.61, s * 0.57, s * 0.86], fill=(0, 0, 0, 0))
    elif name == "book":
        d.rounded_rectangle([s * 0.18, s * 0.14, s * 0.82, s * 0.86], radius=s * 0.08, outline=c, width=w)
        d.line([(s * 0.34, s * 0.14), (s * 0.34, s * 0.86)], fill=c, width=w)
        d.line([(s * 0.46, s * 0.34), (s * 0.70, s * 0.34)], fill=c, width=max(2, int(w * 0.8)))
        d.line([(s * 0.46, s * 0.50), (s * 0.70, s * 0.50)], fill=c, width=max(2, int(w * 0.8)))
    elif name == "tag":
        d.polygon(
            [(s * 0.15, s * 0.15), (s * 0.52, s * 0.15), (s * 0.87, s * 0.50), (s * 0.50, s * 0.87), (s * 0.15, s * 0.52)],
            outline=c,
            width=w,
        )
        d.ellipse([s * 0.28, s * 0.28, s * 0.40, s * 0.40], fill=c)
    elif name == "students":
        d.ellipse([s * 0.36, s * 0.18, s * 0.64, s * 0.46], fill=c)
        d.chord([s * 0.20, s * 0.50, s * 0.80, s * 0.96], start=180, end=360, fill=c)
        d.ellipse([s * 0.12, s * 0.28, s * 0.32, s * 0.48], fill=c)
        d.ellipse([s * 0.68, s * 0.28, s * 0.88, s * 0.48], fill=c)
    elif name == "loans":
        d.line([(s * 0.18, s * 0.34), (s * 0.80, s * 0.34)], fill=c, width=w)
        d.polygon([(s * 0.87, s * 0.34), (s * 0.67, s * 0.19), (s * 0.67, s * 0.49)], fill=c)
        d.line([(s * 0.20, s * 0.66), (s * 0.82, s * 0.66)], fill=c, width=w)
        d.polygon([(s * 0.13, s * 0.66), (s * 0.33, s * 0.51), (s * 0.33, s * 0.81)], fill=c)
    elif name == "admins":
        d.polygon(
            [(s * 0.50, s * 0.12), (s * 0.82, s * 0.24), (s * 0.78, s * 0.62), (s * 0.50, s * 0.88), (s * 0.22, s * 0.62), (s * 0.18, s * 0.24)],
            outline=c,
            width=w,
        )
        d.ellipse([s * 0.41, s * 0.32, s * 0.59, s * 0.50], fill=c)
        d.chord([s * 0.34, s * 0.52, s * 0.66, s * 0.74], start=180, end=360, fill=c)
    elif name == "stats":
        d.rectangle([s * 0.16, s * 0.54, s * 0.32, s * 0.84], fill=c)
        d.rectangle([s * 0.42, s * 0.30, s * 0.58, s * 0.84], fill=c)
        d.rectangle([s * 0.68, s * 0.16, s * 0.84, s * 0.84], fill=c)
    elif name == "profile":
        d.ellipse([s * 0.33, s * 0.16, s * 0.67, s * 0.50], fill=c)
        d.chord([s * 0.18, s * 0.54, s * 0.82, s * 0.98], start=180, end=360, fill=c)
    elif name == "logout":
        d.arc([s * 0.18, s * 0.18, s * 0.82, s * 0.82], start=130, end=410, fill=c, width=w)
        d.line([(s * 0.50, s * 0.12), (s * 0.50, s * 0.48)], fill=c, width=w)
    elif name == "clock":
        d.ellipse([s * 0.14, s * 0.14, s * 0.86, s * 0.86], outline=c, width=w)
        d.line([(s * 0.50, s * 0.50), (s * 0.50, s * 0.28)], fill=c, width=w)
        d.line([(s * 0.50, s * 0.50), (s * 0.68, s * 0.60)], fill=c, width=w)
    elif name == "search":
        d.ellipse([s * 0.16, s * 0.16, s * 0.66, s * 0.66], outline=c, width=w)
        d.line([(s * 0.58, s * 0.58), (s * 0.84, s * 0.84)], fill=c, width=w)
    elif name == "plus":
        d.line([(s * 0.50, s * 0.20), (s * 0.50, s * 0.80)], fill=c, width=w)
        d.line([(s * 0.20, s * 0.50), (s * 0.80, s * 0.50)], fill=c, width=w)
    elif name == "edit":
        d.polygon([(s * 0.20, s * 0.68), (s * 0.66, s * 0.22), (s * 0.78, s * 0.34), (s * 0.32, s * 0.80)], fill=c)
        d.polygon([(s * 0.16, s * 0.84), (s * 0.20, s * 0.68), (s * 0.32, s * 0.80)], fill=c)
    elif name == "trash":
        d.line([(s * 0.20, s * 0.26), (s * 0.80, s * 0.26)], fill=c, width=w)
        d.rectangle([s * 0.38, s * 0.14, s * 0.62, s * 0.26], outline=c, width=max(2, int(w * 0.8)))
        d.rectangle([s * 0.26, s * 0.26, s * 0.74, s * 0.84], outline=c, width=w)
        d.line([(s * 0.42, s * 0.40), (s * 0.42, s * 0.72)], fill=c, width=max(2, int(w * 0.8)))
        d.line([(s * 0.58, s * 0.40), (s * 0.58, s * 0.72)], fill=c, width=max(2, int(w * 0.8)))
    elif name == "refresh":
        d.arc([s * 0.18, s * 0.18, s * 0.82, s * 0.82], start=35, end=315, fill=c, width=w)
        d.polygon([(s * 0.84, s * 0.36), (s * 0.66, s * 0.34), (s * 0.76, s * 0.18)], fill=c)
    elif name == "lock":
        d.arc([s * 0.30, s * 0.14, s * 0.70, s * 0.54], start=180, end=360, fill=c, width=w)
        d.rounded_rectangle([s * 0.22, s * 0.42, s * 0.78, s * 0.86], radius=s * 0.08, fill=c)
    elif name == "eye":
        d.arc([s * 0.12, s * 0.26, s * 0.88, s * 0.74], start=180, end=360, fill=c, width=w)
        d.arc([s * 0.12, s * 0.26, s * 0.88, s * 0.74], start=0, end=180, fill=c, width=w)
        d.ellipse([s * 0.40, s * 0.40, s * 0.60, s * 0.60], fill=c)
    elif name == "eye_off":
        d.arc([s * 0.12, s * 0.26, s * 0.88, s * 0.74], start=180, end=360, fill=c, width=w)
        d.arc([s * 0.12, s * 0.26, s * 0.88, s * 0.74], start=0, end=180, fill=c, width=w)
        d.line([(s * 0.20, s * 0.80), (s * 0.80, s * 0.20)], fill=c, width=w)
    elif name == "check":
        d.line([(s * 0.18, s * 0.52), (s * 0.42, s * 0.76), (s * 0.82, s * 0.26)], fill=c, width=w)
    elif name == "question":
        d.ellipse([s * 0.10, s * 0.10, s * 0.90, s * 0.90], fill=c)
        white = (255, 255, 255, 255)
        d.arc([s * 0.34, s * 0.24, s * 0.66, s * 0.52], start=170, end=30, fill=white, width=w)
        d.line([(s * 0.50, s * 0.48), (s * 0.50, s * 0.60)], fill=white, width=w)
        d.ellipse([s * 0.45, s * 0.68, s * 0.55, s * 0.78], fill=white)
    elif name == "reservation":
        # Marque-page + étoile/check
        d.polygon(
            [(s * 0.24, s * 0.12), (s * 0.76, s * 0.12), (s * 0.76, s * 0.88), (s * 0.50, s * 0.70), (s * 0.24, s * 0.88)],
            outline=c,
            width=w,
        )
        d.line([(s * 0.38, s * 0.42), (s * 0.47, s * 0.52), (s * 0.64, s * 0.34)], fill=c, width=max(2, int(w * 0.8)))
    elif name == "exchange":
        # Import / Export (flèche haut + flèche bas)
        d.line([(s * 0.32, s * 0.22), (s * 0.32, s * 0.76)], fill=c, width=w)
        d.polygon([(s * 0.32, s * 0.14), (s * 0.16, s * 0.34), (s * 0.48, s * 0.34)], fill=c)
        d.line([(s * 0.68, s * 0.24), (s * 0.68, s * 0.78)], fill=c, width=w)
        d.polygon([(s * 0.68, s * 0.86), (s * 0.52, s * 0.66), (s * 0.84, s * 0.66)], fill=c)
    elif name == "upload":
        d.line([(s * 0.50, s * 0.68), (s * 0.50, s * 0.18)], fill=c, width=w)
        d.polygon([(s * 0.50, s * 0.12), (s * 0.30, s * 0.34), (s * 0.70, s * 0.34)], fill=c)
        d.line([(s * 0.16, s * 0.68), (s * 0.16, s * 0.84), (s * 0.84, s * 0.84), (s * 0.84, s * 0.68)], fill=c, width=w)
    elif name == "download":
        d.line([(s * 0.50, s * 0.14), (s * 0.50, s * 0.62)], fill=c, width=w)
        d.polygon([(s * 0.50, s * 0.70), (s * 0.30, s * 0.48), (s * 0.70, s * 0.48)], fill=c)
        d.line([(s * 0.16, s * 0.68), (s * 0.16, s * 0.84), (s * 0.84, s * 0.84), (s * 0.84, s * 0.68)], fill=c, width=w)
    elif name == "audit":
        # Document avec lignes de journal
        d.rounded_rectangle([s * 0.20, s * 0.12, s * 0.80, s * 0.88], radius=s * 0.08, outline=c, width=w)
        for y in (0.34, 0.50, 0.66):
            d.line([(s * 0.34, s * y), (s * 0.66, s * y)], fill=c, width=max(2, int(w * 0.75)))
    elif name == "settings":
        # Engrenage sobre
        d.ellipse([s * 0.30, s * 0.30, s * 0.70, s * 0.70], outline=c, width=w)
        import math
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            x1 = s * (0.50 + 0.22 * math.cos(rad))
            y1 = s * (0.50 + 0.22 * math.sin(rad))
            x2 = s * (0.50 + 0.36 * math.cos(rad))
            y2 = s * (0.50 + 0.36 * math.sin(rad))
            d.line([(x1, y1), (x2, y2)], fill=c, width=max(3, int(w * 1.15)))
    elif name == "extend":
        # Calendrier avec +
        d.rounded_rectangle([s * 0.16, s * 0.22, s * 0.84, s * 0.86], radius=s * 0.08, outline=c, width=w)
        d.line([(s * 0.16, s * 0.40), (s * 0.84, s * 0.40)], fill=c, width=w)
        d.line([(s * 0.34, s * 0.14), (s * 0.34, s * 0.28)], fill=c, width=w)
        d.line([(s * 0.66, s * 0.14), (s * 0.66, s * 0.28)], fill=c, width=w)
        d.line([(s * 0.50, s * 0.52), (s * 0.50, s * 0.74)], fill=c, width=max(2, int(w * 0.85)))
        d.line([(s * 0.39, s * 0.63), (s * 0.61, s * 0.63)], fill=c, width=max(2, int(w * 0.85)))
    elif name == "pdf":
        d.rounded_rectangle([s * 0.18, s * 0.12, s * 0.82, s * 0.88], radius=s * 0.08, outline=c, width=w)
        d.polygon([(s * 0.60, s * 0.12), (s * 0.82, s * 0.34), (s * 0.60, s * 0.34)], fill=c)
        d.line([(s * 0.32, s * 0.56), (s * 0.68, s * 0.56)], fill=c, width=max(2, int(w * 0.8)))
        d.line([(s * 0.32, s * 0.70), (s * 0.58, s * 0.70)], fill=c, width=max(2, int(w * 0.8)))
    elif name == "alert":
        d.polygon([(s * 0.50, s * 0.14), (s * 0.88, s * 0.84), (s * 0.12, s * 0.84)], outline=c, width=w)
        d.line([(s * 0.50, s * 0.38), (s * 0.50, s * 0.62)], fill=c, width=w)
        d.ellipse([s * 0.45, s * 0.68, s * 0.55, s * 0.78], fill=c)
    elif name == "avatar_default":
        bg = _hex_rgba("#DCE7F2")
        fg = _hex_rgba(COLORS["blue_info"])
        d.ellipse([s * 0.04, s * 0.04, s * 0.96, s * 0.96], fill=bg)
        d.ellipse([s * 0.32, s * 0.20, s * 0.68, s * 0.56], fill=fg)
        d.chord([s * 0.16, s * 0.58, s * 0.84, s * 1.04], start=180, end=360, fill=fg)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def ensure_assets(force: bool = False) -> None:
    """Crée ou régénère les actifs graphiques PNG dans assets/."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    logo_path = ASSETS_DIR / "logo.png"
    if force or not logo_path.exists():
        generate_logo(logo_path, size=180)

    logo_sm_path = ICONS_DIR / "logo_sm.png"
    if force or not logo_sm_path.exists():
        generate_logo(logo_sm_path, size=36)

    specs: list[tuple[str, str, str, int]] = [
        # Sidebar (blanc)
        ("nav_home.png", "home", COLORS["white"], 19),
        ("nav_book.png", "book", COLORS["white"], 19),
        ("nav_tag.png", "tag", COLORS["white"], 19),
        ("nav_students.png", "students", COLORS["white"], 19),
        ("nav_loans.png", "loans", COLORS["white"], 19),
        ("nav_reservation.png", "reservation", COLORS["white"], 19),
        ("nav_admins.png", "admins", COLORS["white"], 19),
        ("nav_stats.png", "stats", COLORS["white"], 19),
        ("nav_exchange.png", "exchange", COLORS["white"], 19),
        ("nav_audit.png", "audit", COLORS["white"], 19),
        ("nav_settings.png", "settings", COLORS["white"], 19),
        ("nav_profile.png", "profile", COLORS["white"], 19),
        ("nav_logout.png", "logout", COLORS["white"], 19),
        # Header / titres (bleu marine)
        ("hdr_home.png", "home", COLORS["navy"], 23),
        ("hdr_book.png", "book", COLORS["navy"], 23),
        ("hdr_tag.png", "tag", COLORS["navy"], 23),
        ("hdr_students.png", "students", COLORS["navy"], 23),
        ("hdr_loans.png", "loans", COLORS["navy"], 23),
        ("hdr_reservation.png", "reservation", COLORS["navy"], 23),
        ("hdr_admins.png", "admins", COLORS["navy"], 23),
        ("hdr_stats.png", "stats", COLORS["navy"], 23),
        ("hdr_exchange.png", "exchange", COLORS["navy"], 23),
        ("hdr_audit.png", "audit", COLORS["navy"], 23),
        ("hdr_settings.png", "settings", COLORS["navy"], 23),
        ("hdr_profile.png", "profile", COLORS["navy"], 23),
        # KPI cartes
        ("kpi_books.png", "book", COLORS["blue_info"], 32),
        ("kpi_students.png", "students", COLORS["sage"], 32),
        ("kpi_loans.png", "loans", COLORS["gold"], 32),
        ("kpi_overdue.png", "clock", COLORS["red"], 32),
        ("kpi_available.png", "check", COLORS["sage"], 32),
        ("kpi_reservation.png", "reservation", COLORS["purple"], 32),
        # Actions / formulaires
        ("user_gray.png", "profile", COLORS["gray"], 17),
        ("lock_gray.png", "lock", COLORS["gray"], 17),
        ("eye.png", "eye", COLORS["gray"], 17),
        ("eye_off.png", "eye_off", COLORS["gray"], 17),
        ("search.png", "search", COLORS["gray"], 16),
        ("plus_white.png", "plus", COLORS["white"], 15),
        ("edit_white.png", "edit", COLORS["white"], 15),
        ("trash_white.png", "trash", COLORS["white"], 15),
        ("refresh_navy.png", "refresh", COLORS["navy"], 15),
        ("check_white.png", "check", COLORS["white"], 15),
        ("extend_navy.png", "extend", COLORS["navy"], 15),
        ("extend_white.png", "extend", COLORS["white"], 15),
        ("upload_white.png", "upload", COLORS["white"], 15),
        ("download_navy.png", "download", COLORS["navy"], 15),
        ("download_white.png", "download", COLORS["white"], 15),
        ("pdf_white.png", "pdf", COLORS["white"], 15),
        ("pdf_navy.png", "pdf", COLORS["navy"], 15),
        ("alert_red.png", "alert", COLORS["red"], 20),
        ("alert_gold.png", "alert", COLORS["gold_text"], 20),
        ("question_blue.png", "question", COLORS["blue_info"], 42),
        ("avatar_default.png", "avatar_default", COLORS["blue_info"], 112),
        ("avatar_sm.png", "avatar_default", COLORS["blue_info"], 30),
    ]

    for filename, shape, color_hex, sz in specs:
        target = ICONS_DIR / filename
        if force or not target.exists():
            icon = _draw_icon(shape, color_hex, size=sz)
            icon.save(target, "PNG")
