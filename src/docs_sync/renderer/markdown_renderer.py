"""Deterministic Markdown rendering for normalized repository metadata."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from langdetect import DetectorFactory, LangDetectException, detect_langs

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import read_text_limited
from docs_sync.models import NOT_FOUND, ProjectMetadata

DetectorFactory.seed = 0

_IST = ZoneInfo("Asia/Kolkata")
_MARKDOWN_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+.!|~-])")
_LANGUAGE_ALIASES = {
    "en": "en",
    "english": "en",
    "es": "es",
    "spanish": "es",
    "español": "es",
    "fr": "fr",
    "french": "fr",
    "français": "fr",
    "de": "de",
    "german": "de",
    "deutsch": "de",
}
_LABELS = {
    "en": {
        "title": "Project Documentation",
        "overview": "Project Overview",
        "name": "Project name",
        "version": "Version",
        "description": "Description",
        "metadata": "Project Metadata",
        "dependencies": "Dependencies",
        "environment": "Environment Variables",
        "routes": "API Routes",
        "functions": "Functions and Keywords",
        "directories": "Directory Structure",
        "configuration_files": "Configuration Files",
        "configuration_metadata": "Configuration Metadata",
        "synchronization": "Synchronization",
        "timestamp": "Last synchronized",
    },
    "es": {
        "title": "Documentación del proyecto",
        "overview": "Resumen del proyecto",
        "name": "Nombre del proyecto",
        "version": "Versión",
        "description": "Descripción",
        "metadata": "Metadatos del proyecto",
        "dependencies": "Dependencias",
        "environment": "Variables de entorno",
        "routes": "Rutas de API",
        "functions": "Funciones y palabras clave",
        "directories": "Estructura de directorios",
        "configuration_files": "Archivos de configuración",
        "configuration_metadata": "Metadatos de configuración",
        "synchronization": "Sincronización",
        "timestamp": "Última sincronización",
    },
    "fr": {
        "title": "Documentation du projet",
        "overview": "Présentation du projet",
        "name": "Nom du projet",
        "version": "Version",
        "description": "Description",
        "metadata": "Métadonnées du projet",
        "dependencies": "Dépendances",
        "environment": "Variables d’environnement",
        "routes": "Routes API",
        "functions": "Fonctions et mots-clés",
        "directories": "Structure des répertoires",
        "configuration_files": "Fichiers de configuration",
        "configuration_metadata": "Métadonnées de configuration",
        "synchronization": "Synchronisation",
        "timestamp": "Dernière synchronisation",
    },
    "de": {
        "title": "Projektdokumentation",
        "overview": "Projektübersicht",
        "name": "Projektname",
        "version": "Version",
        "description": "Beschreibung",
        "metadata": "Projektmetadaten",
        "dependencies": "Abhängigkeiten",
        "environment": "Umgebungsvariablen",
        "routes": "API-Routen",
        "functions": "Funktionen und Schlüsselwörter",
        "directories": "Verzeichnisstruktur",
        "configuration_files": "Konfigurationsdateien",
        "configuration_metadata": "Konfigurationsmetadaten",
        "synchronization": "Synchronisierung",
        "timestamp": "Zuletzt synchronisiert",
    },
}


class MarkdownRenderer:
    """Render one document using the selected or detected language."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def render(
        self,
        metadata: ProjectMetadata,
        *,
        language: str | None = None,
        timestamp: datetime | None = None,
    ) -> str:
        if not isinstance(metadata, ProjectMetadata):
            raise TypeError("MarkdownRenderer requires ProjectMetadata.")
        language_code = self.resolve_language(language)
        labels = _LABELS[language_code]

        fields = metadata.to_document_fields()
        now = timestamp if timestamp is not None else self._clock()
        if not isinstance(now, datetime):
            raise SyncError(
                ErrorCode.GENERATION_FAILED,
                "The synchronization clock returned an invalid value.",
            )
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        ist = now.astimezone(_IST)

        lines = [
            f"# {labels['title']}",
            "",
            f"## {labels['overview']}",
            "",
            f"- {labels['name']}: {self._escape_text(fields['project_name'])}",
            f"- {labels['version']}: {self._escape_text(fields['version'])}",
            f"- {labels['description']}: {self._escape_text(fields['description'])}",
            "",
            f"## {labels['metadata']}",
            "",
            f"### {labels['dependencies']}",
            *self._render_collection(fields["dependencies"]),
            "",
            f"### {labels['environment']}",
            *self._render_collection(fields["environment_variables"]),
            "",
            f"### {labels['routes']}",
            *self._render_collection(fields["api_routes"]),
            "",
            f"### {labels['functions']}",
            *self._render_collection(fields["functions"]),
            "",
            f"### {labels['directories']}",
            *self._render_collection(fields["directory_structure"]),
            "",
            f"### {labels['configuration_files']}",
            *self._render_collection(fields["configuration_files"]),
            "",
            f"### {labels['configuration_metadata']}",
            *self._render_collection(fields["configuration_metadata"]),
            "",
            f"## {labels['synchronization']}",
            "",
            f"- {labels['timestamp']}: {ist.strftime('%Y-%m-%d %H:%M:%S')} IST",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def resolve_language(language: str | None) -> str:
        if not isinstance(language, str) or not language.strip():
            raise SyncError(
                ErrorCode.LANGUAGE_RESOLUTION_FAILED,
                "A supported document language must be selected or detected.",
            )
        normalized = _LANGUAGE_ALIASES.get(language.strip().casefold())
        if normalized is None:
            raise SyncError(
                ErrorCode.LANGUAGE_RESOLUTION_FAILED,
                "The selected document language is not supported.",
            )
        return normalized

    @classmethod
    def resolve_existing_language(cls, root: Path) -> str | None:
        repository_root = root.resolve()
        candidates: list[Path] = [
            repository_root / "Project_DOCS.md",
            repository_root / "README.md",
        ]
        candidates.extend(
            sorted(
                (
                    path
                    for path in repository_root.glob("*.md")
                    if path.name.casefold() not in {"project_docs.md", "readme.md"}
                ),
                key=lambda path: path.name.casefold(),
            )
        )

        for candidate in candidates:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            text = read_text_limited(candidate)
            sample = text[:8192]
            if len(sample.strip()) < 80:
                continue
            try:
                detections = detect_langs(sample)
            except LangDetectException:
                continue
            if not detections or detections[0].prob < 0.70:
                continue
            detected = detections[0].lang
            if detected in _LABELS:
                return detected
        return None

    @staticmethod
    def _escape_text(value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            return NOT_FOUND
        escaped = _MARKDOWN_SPECIAL.sub(r"\\\1", value)
        return escaped.replace("\r", " ").replace("\n", " ")

    @classmethod
    def _render_collection(cls, value: object) -> list[str]:
        if value == NOT_FOUND:
            return ["- " + NOT_FOUND]
        if not isinstance(value, tuple):
            return ["- " + cls._escape_text(value)]
        if not value:
            return ["- " + NOT_FOUND]
        return [f"- {cls._escape_text(item)}" for item in value]
