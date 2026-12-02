"""Deterministic Markdown rendering for normalized repository metadata."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import NOT_FOUND, ProjectMetadata

_IST = ZoneInfo("Asia/Kolkata")
_MARKDOWN_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+.!|~-])")


class MarkdownRenderer:
    """Render the fixed English project document structure."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def render(
        self,
        metadata: ProjectMetadata,
        *,
        language: str | None = None,
    ) -> str:
        if not isinstance(metadata, ProjectMetadata):
            raise TypeError("MarkdownRenderer requires ProjectMetadata.")
        resolved_language = self.resolve_language(language)

        fields = metadata.to_document_fields()
        now = self._clock()
        if not isinstance(now, datetime):
            raise SyncError(
                ErrorCode.GENERATION_FAILED,
                "The synchronization clock returned an invalid value.",
            )
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        ist = now.astimezone(_IST)

        if resolved_language != "English":
            raise SyncError(
                ErrorCode.LANGUAGE_RESOLUTION_FAILED,
                "Only the English document language is currently supported.",
            )

        lines = [
            "# Project Documentation",
            "",
            "## Project Overview",
            "",
            f"- Project name: {self._escape_text(fields['project_name'])}",
            f"- Version: {self._escape_text(fields['version'])}",
            "",
            "## Project Metadata",
            "",
            "### Dependencies",
            *self._render_collection(fields["dependencies"]),
            "",
            "### Environment Variables",
            *self._render_collection(fields["environment_variables"]),
            "",
            "### API Routes",
            *self._render_collection(fields["api_routes"]),
            "",
            "### Functions and Keywords",
            *self._render_collection(fields["functions"]),
            "",
            "### Directory Structure",
            *self._render_collection(fields["directory_structure"]),
            "",
            "### Configuration Files",
            *self._render_collection(fields["configuration_files"]),
            "",
            "### Configuration Metadata",
            *self._render_collection(fields["configuration_metadata"]),
            "",
            "## Synchronization",
            "",
            f"- Last synchronized: {ist.strftime('%Y-%m-%d %H:%M:%S')} IST",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def resolve_language(language: str | None) -> str:
        if language is None:
            return "English"
        if not isinstance(language, str) or not language.strip():
            raise SyncError(
                ErrorCode.LANGUAGE_RESOLUTION_FAILED,
                "The selected document language is invalid.",
            )
        normalized = language.strip().lower()
        if normalized in {"en", "english"}:
            return "English"
        return language.strip()

    @classmethod
    def resolve_existing_language(cls, root: Path) -> str | None:
        documentation = root / "PROJECT_DOCS.md"
        candidates = (
            documentation,
            root / "README.md",
            *sorted(
                (path for path in root.glob("*.md") if path.is_file()),
                key=lambda path: path.name,
            ),
        )
        languages: set[str] = set()
        for candidate in candidates:
            if not candidate.is_file():
                continue
            try:
                text = candidate.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if re.search(r"[^\x00-\x7F]", text):
                if re.search(r"[^\x00-\x7F]", text):
                    languages.add("Unknown")
            else:
                languages.add("English")
        if len(languages) == 1:
            return "English" if "English" in languages else None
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
