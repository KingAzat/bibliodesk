"""Contrôleur des outils avancés : Import/Export, PDF, Audit et Paramètres."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from controllers.auth_controller import AuthController
from services.audit_service import AuditService
from services.import_export_service import ImportExportService
from services.pdf_service import PdfService
from services.settings_service import SettingsService


class AdminToolsController:
    def __init__(self, auth_controller: AuthController) -> None:
        self.auth = auth_controller

    # Import / Export
    def read_tabular_file(self, path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
        return ImportExportService.read_tabular_file(path)

    def auto_map_columns(self, entity: str, headers: list[str]) -> dict[str, Optional[str]]:
        return ImportExportService.auto_map_columns(entity, headers)

    def preview_import(
        self, entity: str, raw_rows: list[dict[str, str]], mapping: dict[str, Optional[str]], mode: str = "skip"
    ) -> dict[str, Any]:
        return ImportExportService.preview_import(
            self.auth.current_user, entity, raw_rows, mapping, mode=mode  # type: ignore[arg-type]
        )

    def execute_import(
        self,
        entity: str,
        raw_rows: list[dict[str, str]],
        mapping: dict[str, Optional[str]],
        mode: str = "skip",
        auto_create_categories: bool = True,
        default_student_password: str = "Etudiant@2026",
    ) -> dict[str, Any]:
        return ImportExportService.execute_import(
            self.auth.current_user,  # type: ignore[arg-type]
            entity,
            raw_rows,
            mapping,
            mode=mode,
            auto_create_categories=auto_create_categories,
            default_student_password=default_student_password,
        )

    def generate_template(self, entity: str, output_path: str | Path) -> Path:
        return ImportExportService.generate_template(entity, output_path)

    def export_dataset(self, dataset: str, output_path: str | Path) -> int:
        return ImportExportService.export_dataset(
            self.auth.current_user, dataset, output_path  # type: ignore[arg-type]
        )

    def export_full_backup(self, output_path: str | Path) -> dict[str, int]:
        return ImportExportService.export_full_backup(
            self.auth.current_user, output_path  # type: ignore[arg-type]
        )

    def restore_full_backup(self, file_path: str | Path) -> dict[str, int]:
        return ImportExportService.restore_full_backup(
            self.auth.current_user, file_path  # type: ignore[arg-type]
        )

    # PDF
    def generate_library_report_pdf(self, output_path: str | Path, months: int = 12) -> Path:
        return PdfService.generate_library_report_pdf(
            self.auth.current_user, output_path, months=months  # type: ignore[arg-type]
        )

    def generate_loan_receipt_pdf(self, location_id: int, output_path: str | Path) -> Path:
        return PdfService.generate_loan_receipt_pdf(
            self.auth.current_user, location_id, output_path  # type: ignore[arg-type]
        )

    def generate_overdue_notice_pdf(self, output_path: str | Path, location_id: Optional[int] = None) -> Path:
        return PdfService.generate_overdue_notice_pdf(
            self.auth.current_user, output_path, location_id=location_id  # type: ignore[arg-type]
        )

    def generate_catalog_pdf(self, output_path: str | Path) -> Path:
        return PdfService.generate_catalog_pdf(
            self.auth.current_user, output_path  # type: ignore[arg-type]
        )

    # Audit
    def list_audit_logs(
        self, search: str = "", action: Optional[str] = None, entite: Optional[str] = None
    ) -> list[dict]:
        return AuditService.list_logs(
            self.auth.current_user, search=search, action=action, entite=entite  # type: ignore[arg-type]
        )

    def list_audit_entities(self) -> list[str]:
        return AuditService.distinct_entities(self.auth.current_user)  # type: ignore[arg-type]

    # Paramètres
    def get_settings(self) -> dict[str, str]:
        return SettingsService.get_all_settings()

    def update_settings(self, updates: dict[str, str]) -> dict[str, str]:
        return SettingsService.update_settings(self.auth.current_user, updates)  # type: ignore[arg-type]
