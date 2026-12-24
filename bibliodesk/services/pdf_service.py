"""Générateur de rapports, reçus d'emprunt et relances PDF (ReportLab)."""

from __future__ import annotations

import io
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import COLORS
from database.connection import DatabaseManager
from services.audit_service import AuditService
from services.settings_service import SettingsService
from services.statistiques_service import StatistiquesService
from utils.helpers import format_code, format_date_fr, statut_location_label, truncate_text
from utils.security import require_admin
from utils.validators import ValidationError

NAVY = colors.HexColor(COLORS["navy"])
GOLD = colors.HexColor(COLORS["gold"])
SAGE = colors.HexColor(COLORS["sage"])
RED = colors.HexColor(COLORS["red"])
IVORY = colors.HexColor(COLORS["bg"])
MUTED = colors.HexColor(COLORS["text_muted"])


def _header_footer(canvas, doc, lib_name: str, title: str) -> None:
    canvas.saveState()
    w, h = A4
    # Bandeau supérieur bleu marine + filet doré
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 2.1 * cm, w, 2.1 * cm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 2.22 * cm, w, 0.12 * cm, fill=1, stroke=0)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 15)
    canvas.drawString(1.8 * cm, h - 1.15 * cm, "BiblioDesk")
    canvas.setFont("Helvetica", 9)
    canvas.drawString(1.8 * cm, h - 1.68 * cm, lib_name)

    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawRightString(w - 1.8 * cm, h - 1.25 * cm, title)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w - 1.8 * cm, h - 1.68 * cm, f"Édité le {datetime.now().strftime('%d/%m/%Y à %H:%M')}")

    # Pied de page
    canvas.setStrokeColor(colors.HexColor("#E2E0D7"))
    canvas.line(1.8 * cm, 1.3 * cm, w - 1.8 * cm, 1.3 * cm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(1.8 * cm, 0.85 * cm, "Document généré automatiquement par BiblioDesk")
    canvas.drawRightString(w - 1.8 * cm, 0.85 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _styles():
    base = getSampleStyleSheet()
    return {
        "h2": ParagraphStyle("BD_H2", parent=base["Heading2"], fontSize=12, textColor=NAVY, spaceBefore=14, spaceAfter=6),
        "body": ParagraphStyle("BD_Body", parent=base["Normal"], fontSize=9.5, textColor=colors.HexColor("#1E293B"), leading=14),
        "muted": ParagraphStyle("BD_Muted", parent=base["Normal"], fontSize=8.5, textColor=MUTED),
    }


def _render_chart_png(fig: Figure) -> io.BytesIO:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


class PdfService:
    """Exports PDF professionnels (rapport statistique, reçus, relances retard, catalogue)."""

    @staticmethod
    def generate_library_report_pdf(
        current_user: dict, output_path: str | Path, months: int = 12
    ) -> Path:
        actor = require_admin(current_user)
        stats = StatistiquesService.get_admin_dashboard_stats(actor, months=months)
        settings = SettingsService.get_all_settings()
        lib_name = settings.get("nom_bibliotheque", "BiblioDesk")
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        st = _styles()

        doc = SimpleDocTemplate(
            str(path), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=2.8 * cm, bottomMargin=1.8 * cm
        )
        elements = []

        # Synthèse KPI
        elements.append(Paragraph("Synthèse des indicateurs clés", st["h2"]))
        kpi_data = [
            ["Total exemplaires", "Titres", "Disponibles", "Étudiants", "En cours", "En retard"],
            [
                str(stats["total_livres"]),
                str(stats["total_titres"]),
                str(stats["livres_disponibles"]),
                str(stats["total_etudiants"]),
                str(stats["locations_en_cours"]),
                str(stats["locations_en_retard"]),
            ],
        ]
        kpi_tbl = Table(kpi_data, colWidths=[2.9 * cm, 2.3 * cm, 2.8 * cm, 2.6 * cm, 2.6 * cm, 2.6 * cm])
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                    ("BACKGROUND", (0, 1), (-1, 1), IVORY),
                    ("TEXTCOLOR", (0, 1), (-1, 1), NAVY),
                    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 1), (-1, 1), 13),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ]
            )
        )
        elements.append(kpi_tbl)
        elements.append(Spacer(1, 0.5 * cm))

        # Graphique évolution mensuelle
        elements.append(Paragraph(f"Évolution mensuelle des emprunts ({months} mois)", st["h2"]))
        m_data = stats["monthly_loans"]
        fig = Figure(figsize=(7.2, 2.9), dpi=130)
        ax = fig.add_subplot(111)
        labels = [d["label"] for d in m_data]
        vals = [int(d["total"]) for d in m_data]
        ax.plot(labels, vals, color=COLORS["blue_info"], marker="o", linewidth=2)
        ax.fill_between(range(len(labels)), vals, color=COLORS["blue_info"], alpha=0.14)
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(axis="x", labelsize=7.5, rotation=28)
        ax.set_ylim(bottom=0)
        elements.append(RLImage(_render_chart_png(fig), width=16.5 * cm, height=6.6 * cm))
        elements.append(Spacer(1, 0.4 * cm))

        # Répartition par catégorie + Top livres
        elements.append(Paragraph("Répartition par catégorie", st["h2"]))
        cat_rows = [["Catégorie", "Titres", "Exemplaires"]] + [
            [c["categorie"], str(c["nb_titres"]), str(c["total_exemplaires"])]
            for c in stats["books_by_category"]
        ]
        cat_tbl = Table(cat_rows, colWidths=[9.5 * cm, 3.5 * cm, 3.5 * cm])
        cat_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SAGE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, IVORY]),
                    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(cat_tbl)

        elements.append(Paragraph("Livres les plus empruntés", st["h2"]))
        top_rows = [["Titre", "Emprunts"]] + [
            [truncate_text(b["titre"], 55), str(b["total_emprunts"])]
            for b in stats["top_borrowed_books"]
        ]
        top_tbl = Table(top_rows, colWidths=[13.0 * cm, 3.5 * cm])
        top_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, IVORY]),
                    ("ALIGN", (1, 0), (1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(top_tbl)

        doc.build(
            elements,
            onFirstPage=lambda c, d: _header_footer(c, d, lib_name, "Rapport Statistique"),
            onLaterPages=lambda c, d: _header_footer(c, d, lib_name, "Rapport Statistique"),
        )
        AuditService.log(actor, "EXPORT", "Rapport PDF", f"Génération rapport statistique ({path.name}).")
        return path

    @staticmethod
    def generate_loan_receipt_pdf(
        current_user: dict, location_id: int, output_path: str | Path
    ) -> Path:
        actor = require_admin(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT loc.*, u.nom AS etu_nom, u.prenom AS etu_prenom, u.matricule, u.email, u.telephone,
                       l.titre, l.auteur, l.isbn
                FROM locations loc
                INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                INNER JOIN livres l ON l.id = loc.livre_id
                WHERE loc.id = %s
                LIMIT 1
                """,
                (location_id,),
            )
            loc = cursor.fetchone()
        if not loc:
            raise ValidationError("Location introuvable.")

        settings = SettingsService.get_all_settings()
        lib_name = settings.get("nom_bibliotheque", "BiblioDesk")
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        st = _styles()

        doc = SimpleDocTemplate(
            str(path), pagesize=A4, leftMargin=2.0 * cm, rightMargin=2.0 * cm, topMargin=2.9 * cm, bottomMargin=2.0 * cm
        )
        elements = [
            Paragraph(f"Reçu de location — {format_code('LOC', loc['id'])}", st["h2"]),
            Spacer(1, 0.3 * cm),
        ]
        info_rows = [
            ["Emprunteur", f"{loc['etu_prenom']} {loc['etu_nom']} ({loc.get('matricule') or '—'})"],
            ["Email / Téléphone", f"{loc['email']}  •  {loc.get('telephone') or '—'}"],
            ["Ouvrage", f"{loc['titre']} — {loc['auteur']}"],
            ["ISBN", loc.get("isbn") or "Non renseigné"],
            ["Date d'emprunt", format_date_fr(loc["date_emprunt"])],
            ["Date de retour prévue", format_date_fr(loc["date_retour_prevue"])],
            ["Date de retour effective", format_date_fr(loc["date_retour_effective"])],
            ["Statut actuel", statut_location_label(loc["statut"])],
        ]
        tbl = Table(info_rows, colWidths=[5.5 * cm, 11.0 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), IVORY),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        elements.append(tbl)
        elements.append(Spacer(1, 0.8 * cm))
        elements.append(
            Paragraph(
                f"Merci de restituer l'ouvrage au plus tard le <b>{format_date_fr(loc['date_retour_prevue'])}</b>. "
                f"Pour toute prolongation, contactez {settings.get('email_contact', 'contact@bibliodesk.com')} "
                f"({settings.get('telephone_contact', '')}).",
                st["body"],
            )
        )
        doc.build(
            elements,
            onFirstPage=lambda c, d: _header_footer(c, d, lib_name, "Reçu d'Emprunt"),
            onLaterPages=lambda c, d: _header_footer(c, d, lib_name, "Reçu d'Emprunt"),
        )
        AuditService.log(actor, "EXPORT", "Reçu PDF", f"Reçu {format_code('LOC', location_id)} généré.")
        return path

    @staticmethod
    def generate_overdue_notice_pdf(
        current_user: dict, output_path: str | Path, location_id: Optional[int] = None
    ) -> Path:
        actor = require_admin(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            if location_id is not None:
                cursor.execute(
                    """
                    SELECT loc.*, u.nom AS etu_nom, u.prenom AS etu_prenom, u.matricule, u.email, l.titre, l.auteur
                    FROM locations loc
                    INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                    INNER JOIN livres l ON l.id = loc.livre_id
                    WHERE loc.id = %s
                    """,
                    (location_id,),
                )
            else:
                cursor.execute(
                    """
                    SELECT loc.*, u.nom AS etu_nom, u.prenom AS etu_prenom, u.matricule, u.email, l.titre, l.auteur
                    FROM locations loc
                    INNER JOIN utilisateurs u ON u.id = loc.utilisateur_id
                    INNER JOIN livres l ON l.id = loc.livre_id
                    WHERE loc.statut = 'en_retard'
                    ORDER BY loc.date_retour_prevue ASC
                    """
                )
            items = cursor.fetchall()
        if not items:
            raise ValidationError("Aucune location en retard à notifier.")

        settings = SettingsService.get_all_settings()
        lib_name = settings.get("nom_bibliotheque", "BiblioDesk")
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        st = _styles()

        doc = SimpleDocTemplate(
            str(path), pagesize=A4, leftMargin=2.0 * cm, rightMargin=2.0 * cm, topMargin=2.9 * cm, bottomMargin=2.0 * cm
        )
        elements = []
        for idx, loc in enumerate(items):
            if idx > 0:
                elements.append(PageBreak())
            days_late = max(0, (date.today() - loc["date_retour_prevue"]).days)
            elements.append(Paragraph("Avis de relance — Retard de restitution", st["h2"]))
            elements.append(Spacer(1, 0.3 * cm))
            elements.append(
                Paragraph(
                    f"À l'attention de <b>{loc['etu_prenom']} {loc['etu_nom']}</b> (Matricule : {loc.get('matricule') or '—'})<br/>"
                    f"Email : {loc['email']}",
                    st["body"],
                )
            )
            elements.append(Spacer(1, 0.5 * cm))
            elements.append(
                Paragraph(
                    f"Madame, Monsieur,<br/><br/>"
                    f"Sauf erreur de notre part, l'ouvrage suivant emprunté le <b>{format_date_fr(loc['date_emprunt'])}</b> "
                    f"n'a pas encore été restitué à la {lib_name} :",
                    st["body"],
                )
            )
            elements.append(Spacer(1, 0.4 * cm))
            t = Table(
                [
                    ["Référence", format_code("LOC", loc["id"])],
                    ["Titre", loc["titre"]],
                    ["Auteur", loc["auteur"]],
                    ["Échéance prévue", format_date_fr(loc["date_retour_prevue"])],
                    ["Retard constaté", f"{days_late} jour(s)"],
                ],
                colWidths=[5.0 * cm, 11.5 * cm],
            )
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FCEAEA")),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("TEXTCOLOR", (0, 0), (0, -1), RED),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ]
                )
            )
            elements.append(t)
            elements.append(Spacer(1, 0.5 * cm))
            elements.append(
                Paragraph(
                    f"Nous vous remercions de bien vouloir rapporter cet ouvrage dans les plus brefs délais "
                    f"à l'adresse : {settings.get('adresse_bibliotheque', '')}.<br/><br/>"
                    f"Cordialement,<br/><b>La Direction — {lib_name}</b>",
                    st["body"],
                )
            )

        doc.build(
            elements,
            onFirstPage=lambda c, d: _header_footer(c, d, lib_name, "Relance de Retard"),
            onLaterPages=lambda c, d: _header_footer(c, d, lib_name, "Relance de Retard"),
        )
        AuditService.log(actor, "EXPORT", "Relance PDF", f"{len(items)} avis de retard généré(s) ({path.name}).")
        return path

    @staticmethod
    def generate_catalog_pdf(current_user: dict, output_path: str | Path) -> Path:
        actor = require_admin(current_user)
        with DatabaseManager.get_connection() as (_, cursor):
            cursor.execute(
                """
                SELECT l.id, l.isbn, l.titre, l.auteur, c.nom AS categorie,
                       l.quantite_disponible, l.quantite_totale
                FROM livres l
                INNER JOIN categories c ON c.id = l.categorie_id
                ORDER BY c.nom ASC, l.titre ASC
                """
            )
            books = cursor.fetchall()

        settings = SettingsService.get_all_settings()
        lib_name = settings.get("nom_bibliotheque", "BiblioDesk")
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        st = _styles()

        doc = SimpleDocTemplate(
            str(path), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=2.8 * cm, bottomMargin=1.8 * cm
        )
        elements = [Paragraph(f"Catalogue général — {len(books)} ouvrage(s)", st["h2"])]
        rows = [["ID", "Titre", "Auteur", "Catégorie", "Stock"]]
        for b in books:
            rows.append(
                [
                    format_code("L", b["id"]),
                    truncate_text(b["titre"], 36),
                    truncate_text(b["auteur"], 24),
                    b["categorie"],
                    f"{b['quantite_disponible']}/{b['quantite_totale']}",
                ]
            )
        tbl = Table(rows, colWidths=[1.6 * cm, 6.9 * cm, 4.4 * cm, 3.0 * cm, 1.8 * cm], repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, IVORY]),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("ALIGN", (4, 0), (4, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(tbl)
        doc.build(
            elements,
            onFirstPage=lambda c, d: _header_footer(c, d, lib_name, "Catalogue des Livres"),
            onLaterPages=lambda c, d: _header_footer(c, d, lib_name, "Catalogue des Livres"),
        )
        AuditService.log(actor, "EXPORT", "Catalogue PDF", f"Catalogue PDF exporté ({len(books)} livres).")
        return path
