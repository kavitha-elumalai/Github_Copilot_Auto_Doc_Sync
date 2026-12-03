"""Typed data contracts shared by the documentation sync workflow."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

NOT_FOUND = "Not Found"


def _display_text(value: str | None) -> str:
    if value is not None and not isinstance(value, str):
        raise TypeError("Metadata text fields must be strings or None.")
    return value.strip() if value and value.strip() else NOT_FOUND


def _display_collection(values: tuple[str, ...] | None) -> str | tuple[str, ...]:
    if values is None:
        return NOT_FOUND
    if not isinstance(values, tuple):
        raise TypeError("Metadata collection fields must be tuples or None.")

    normalized: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            raise TypeError("Metadata collections must contain only strings.")
        if value.strip():
            normalized.add(value.strip())
    return tuple(sorted(normalized)) or NOT_FOUND


class ReferenceType(str, Enum):
    """Supported ways to select repository content."""

    WORKING_TREE = "working-tree"
    BRANCH = "branch"
    COMMIT = "commit"
    PULL_REQUEST_HEAD = "pull-request-head"


@dataclass(frozen=True, slots=True)
class RepositoryInput:
    """A repository source and optional immutable or named reference."""

    source: str
    reference_type: ReferenceType = ReferenceType.WORKING_TREE
    reference: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("Repository source must be a non-empty string.")
        if not isinstance(self.reference_type, ReferenceType):
            raise TypeError("Reference type must be a ReferenceType.")

        if self.reference_type is ReferenceType.WORKING_TREE:
            if self.reference is not None:
                raise ValueError("Working-tree input must not include a reference.")
            return

        if not isinstance(self.reference, str) or not self.reference.strip():
            raise ValueError("Selected repository reference must be non-empty.")


@dataclass(frozen=True, slots=True)
class ProjectMetadata:
    """Normalized, documentable metadata; raw file contents do not belong here."""

    project_name: str | None = None
    version: str | None = None
    description: str | None = None
    dependencies: tuple[str, ...] | None = None
    environment_variables: tuple[str, ...] | None = None
    api_routes: tuple[str, ...] | None = None
    functions: tuple[str, ...] | None = None
    directory_structure: tuple[str, ...] | None = None
    configuration_files: tuple[str, ...] | None = None
    configuration_metadata: tuple[str, ...] | None = None

    def to_document_fields(self) -> dict[str, str | tuple[str, ...]]:
        """Return fields with empty or absent values normalized to Not Found."""
        return {
            "project_name": _display_text(self.project_name),
            "version": _display_text(self.version),
            "description": _display_text(self.description),
            "dependencies": _display_collection(self.dependencies),
            "environment_variables": _display_collection(
                self.environment_variables
            ),
            "api_routes": _display_collection(self.api_routes),
            "functions": _display_collection(self.functions),
            "directory_structure": _display_collection(self.directory_structure),
            "configuration_files": _display_collection(self.configuration_files),
            "configuration_metadata": _display_collection(
                self.configuration_metadata
            ),
        }
