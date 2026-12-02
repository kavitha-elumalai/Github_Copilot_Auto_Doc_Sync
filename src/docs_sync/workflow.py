"""Coordinates resolution, extraction, rendering, and safe publication."""

from __future__ import annotations

import ast
import configparser
import tomllib
from pathlib import Path
from typing import Callable

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import read_text_limited
from docs_sync.models import ProjectMetadata, RepositoryInput
from docs_sync.parsers.python_parser import PythonParser
from docs_sync.parsers.robot_parser import RobotParser
from docs_sync.renderer.markdown_renderer import MarkdownRenderer
from docs_sync.resolver.input_resolver import InputResolver
from docs_sync.scanner import scan_repository
from docs_sync.security.env_sanitizer import EnvironmentVariableSanitizer
from docs_sync.security.metadata_sanitizer import (
    normalize_dependency,
    sanitize_metadata_text,
)
from docs_sync.writer import AtomicDocumentWriter


class DocumentationWorkflow:
    def __init__(
        self,
        *,
        resolver: InputResolver | None = None,
        renderer: MarkdownRenderer | None = None,
        clock: Callable[[], object] | None = None,
    ) -> None:
        self._resolver = resolver or InputResolver()
        self._renderer = renderer or MarkdownRenderer(clock=clock)
        self._writer = AtomicDocumentWriter()

    def generate(
        self,
        repository_input: RepositoryInput,
        *,
        language: str | None = None,
        workspace: Path | None = None,
    ) -> Path:
        with self._resolver.resolve(
            repository_input,
            workspace=workspace,
        ) as resolved:
            supported, _unsupported, directories = scan_repository(resolved.root)
            python_files = [
                path for path, _relative in supported if path.suffix.lower() == ".py"
            ]
            robot_files = [
                path
                for path, _relative in supported
                if path.suffix.lower() in {".robot", ".resource"}
            ]
            env_files = [
                path
                for path, _relative in supported
                if self._is_environment_file(path.name)
            ]

            functions: set[str] = set()
            routes: set[str] = set()
            environment_variables: set[str] = set()
            configuration_metadata: set[str] = set()
            sanitizer = EnvironmentVariableSanitizer()

            python_parser = PythonParser()
            for path in python_files:
                result = python_parser.parse_file(path)
                functions.update(result.functions)
                routes.update(result.routes)
                environment_variables.update(
                    sanitizer.extract_python_comments(path)
                )

            robot_parser = RobotParser()
            for path in robot_files:
                result = robot_parser.parse_file(path)
                functions.update(result.keywords)
                functions.update(result.test_cases)
                environment_variables.update(result.environment_variables)
                configuration_metadata.update(result.configuration_metadata)

            for path in env_files:
                environment_variables.update(sanitizer.extract_env_file(path))

            for path, relative in supported:
                if (
                    self._is_metadata_file(relative)
                    and path.suffix.lower() != ".py"
                ):
                    environment_variables.update(
                        sanitizer.extract_configuration_comments(path)
                    )

            (
                project_name,
                version,
                description,
                dependencies,
                configuration_files,
                metadata_file_names,
            ) = self._project_metadata(resolved.root, supported)
            configuration_metadata.update(metadata_file_names)

            metadata = ProjectMetadata(
                project_name=project_name,
                version=version,
                description=description,
                dependencies=dependencies,
                environment_variables=tuple(sorted(environment_variables)) or None,
                api_routes=tuple(sorted(routes)) or None,
                functions=tuple(sorted(functions)) or None,
                directory_structure=directories or None,
                configuration_files=configuration_files,
                configuration_metadata=(
                    tuple(sorted(configuration_metadata))
                    if configuration_metadata
                    else None
                ),
            )

            selected_language = language or self._renderer.resolve_existing_language(
                resolved.root
            )
            if selected_language is None:
                raise SyncError(
                    ErrorCode.LANGUAGE_RESOLUTION_FAILED,
                    "Unable to identify one supported documentation language; provide --language.",
                )
            document = self._renderer.render(
                metadata,
                language=selected_language,
                timestamp=resolved.revision_timestamp,
            )
            publication_root = resolved.publication_root or resolved.root
            return self._writer.write(publication_root, document)

    @staticmethod
    def _is_environment_file(name: str) -> bool:
        normalized = name.lower()
        return (
            normalized == ".env"
            or normalized.startswith(".env.")
            or normalized.endswith(".env")
        )

    @staticmethod
    def _is_metadata_file(relative: str) -> bool:
        name = Path(relative).name.lower()
        return (
            name in {"pyproject.toml", "setup.cfg", "setup.py"}
            or (name.startswith("requirements") and name.endswith(".txt"))
        )

    @classmethod
    def _project_metadata(
        cls,
        root: Path,
        supported_files: tuple[tuple[Path, str], ...],
    ) -> tuple[
        str | None,
        str | None,
        str | None,
        tuple[str, ...] | None,
        tuple[str, ...] | None,
        tuple[str, ...],
    ]:
        project_name: str | None = None
        version: str | None = None
        description: str | None = None
        dependencies: set[str] = set()
        configuration_metadata: set[str] = set()
        root_files = {
            relative: path
            for path, relative in supported_files
            if "/" not in relative and cls._is_metadata_file(relative)
        }

        pyproject = root_files.get("pyproject.toml")
        if pyproject is not None:
            try:
                data = tomllib.loads(read_text_limited(pyproject))
            except tomllib.TOMLDecodeError:
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "Unable to parse pyproject.toml.",
                    path="pyproject.toml",
                ) from None
            project = data.get("project")
            if isinstance(project, dict):
                project_name = sanitize_metadata_text(project.get("name"))
                version = sanitize_metadata_text(project.get("version"))
                description = sanitize_metadata_text(project.get("description"))
                project_dependencies = project.get("dependencies")
                if isinstance(project_dependencies, list):
                    dependencies.update(
                        normalized
                        for item in project_dependencies
                        if (normalized := normalize_dependency(item)) is not None
                    )
            build = data.get("build-system")
            if isinstance(build, dict):
                build_requires = build.get("requires")
                if isinstance(build_requires, list):
                    dependencies.update(
                        normalized
                        for item in build_requires
                        if (normalized := normalize_dependency(item)) is not None
                    )

        setup_cfg = root_files.get("setup.cfg")
        if setup_cfg is not None:
            parser = configparser.ConfigParser(
                interpolation=None,
                strict=True,
            )
            try:
                parser.read_string(read_text_limited(setup_cfg))
            except configparser.Error:
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "Unable to parse setup.cfg.",
                    path="setup.cfg",
                ) from None
            if parser.has_section("metadata"):
                section = parser["metadata"]
                project_name = project_name or sanitize_metadata_text(
                    section.get("name")
                )
                version = version or sanitize_metadata_text(section.get("version"))
                description = description or sanitize_metadata_text(
                    section.get("description")
                )
            if parser.has_section("options"):
                dependencies.update(
                    normalized
                    for item in parser["options"].get(
                        "install_requires", ""
                    ).splitlines()
                    if (normalized := normalize_dependency(item)) is not None
                )

        setup_py = root_files.get("setup.py")
        if setup_py is not None:
            try:
                tree = ast.parse(read_text_limited(setup_py), str(setup_py))
            except SyntaxError:
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "Unable to parse setup.py statically.",
                    path="setup.py",
                ) from None
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for keyword in node.keywords:
                    if keyword.arg not in {
                        "name",
                        "version",
                        "description",
                        "install_requires",
                    }:
                        continue
                    try:
                        value = ast.literal_eval(keyword.value)
                    except (ValueError, TypeError, SyntaxError, MemoryError):
                        continue
                    if keyword.arg in {"name", "version", "description"}:
                        safe_value = sanitize_metadata_text(value)
                        if keyword.arg == "name":
                            project_name = project_name or safe_value
                        elif keyword.arg == "version":
                            version = version or safe_value
                        else:
                            description = description or safe_value
                    elif keyword.arg == "install_requires" and isinstance(
                        value, (list, tuple)
                    ):
                        dependencies.update(
                            normalized
                            for item in value
                            if (normalized := normalize_dependency(item)) is not None
                        )

        requirements_files = sorted(
            (
                path
                for relative, path in root_files.items()
                if Path(relative).name.lower().startswith("requirements")
                and Path(relative).name.lower().endswith(".txt")
            ),
            key=lambda path: path.name.casefold(),
        )
        for requirements in requirements_files:
            dependencies.update(
                normalized
                for line in read_text_limited(requirements).splitlines()
                if (normalized := normalize_dependency(line)) is not None
            )

        configuration_files = tuple(sorted(root_files, key=str.casefold)) or None
        configuration_metadata.update(configuration_files or ())
        return (
            project_name,
            version,
            description,
            tuple(sorted(dependencies)) or None,
            configuration_files,
            tuple(sorted(configuration_metadata)),
        )
