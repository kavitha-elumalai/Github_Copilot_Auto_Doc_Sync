"""Coordinates resolution, extraction, rendering, and safe publication."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path
from typing import Callable

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ProjectMetadata, RepositoryInput
from docs_sync.parsers.python_parser import PythonParser
from docs_sync.parsers.robot_parser import RobotParser
from docs_sync.renderer.markdown_renderer import MarkdownRenderer
from docs_sync.resolver.input_resolver import InputResolver
from docs_sync.scanner import scan_repository
from docs_sync.security.env_sanitizer import EnvironmentVariableSanitizer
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
    ) -> Path:
        with self._resolver.resolve(repository_input) as resolved:
            supported, _unsupported, directories = scan_repository(resolved.root)

            python_files = [path for path, relative in supported if path.suffix.lower() == ".py"]
            robot_files = [
                path
                for path, relative in supported
                if path.suffix.lower() in {".robot", ".resource"}
            ]
            env_files = [
                path
                for path, relative in supported
                if path.name.lower() == ".env"
                or path.name.lower().startswith(".env.")
                or path.name.lower().endswith(".env")
            ]

            functions: set[str] = set()
            routes: set[str] = set()
            environment_variables: set[str] = set()
            configuration_metadata: set[str] = set()

            python_parser = PythonParser()
            for path in python_files:
                result = python_parser.parse_file(path)
                functions.update(result.functions)
                routes.update(result.routes)
            for path in python_files:
                environment_variables.update(
                    EnvironmentVariableSanitizer().extract_python_comments(path)
                )

            robot_parser = RobotParser()
            for path in robot_files:
                result = robot_parser.parse_file(path)
                functions.update(result.keywords)
                functions.update(result.test_cases)
                environment_variables.update(result.environment_variables)
                configuration_metadata.update(result.configuration_metadata)

            for path in env_files:
                environment_variables.update(
                    EnvironmentVariableSanitizer().extract_env_file(path)
                )

            project_name, version, dependencies, pyproject_metadata = (
                self._project_metadata(resolved.root)
            )
            configuration_metadata.update(pyproject_metadata)

            metadata = ProjectMetadata(
                project_name=project_name,
                version=version,
                dependencies=dependencies,
                environment_variables=tuple(sorted(environment_variables)) or None,
                api_routes=tuple(sorted(routes)) or None,
                functions=tuple(sorted(functions)) or None,
                directory_structure=directories or None,
                configuration_metadata=(
                    tuple(sorted(configuration_metadata))
                    if configuration_metadata
                    else None
                ),
            )

            document = self._renderer.render(metadata, language=language)
            publication_root = resolved.publication_root or resolved.root
            output = self._writer.write(publication_root, document)
            return output

    @staticmethod
    def _project_metadata(
        root: Path,
    ) -> tuple[str | None, str | None, tuple[str, ...] | None, tuple[str, ...]]:
        project_name: str | None = None
        version: str | None = None
        dependencies: set[str] = set()
        configuration_metadata: set[str] = set()

        pyproject = root / "pyproject.toml"
        if pyproject.is_file():
            try:
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "Unable to parse pyproject.toml.",
                    path="pyproject.toml",
                ) from error
            project = data.get("project")
            if isinstance(project, dict):
                name = project.get("name")
                if isinstance(name, str) and name.strip():
                    project_name = name.strip()
                version_value = project.get("version")
                if isinstance(version_value, str) and version_value.strip():
                    version = version_value.strip()
                project_dependencies = project.get("dependencies")
                if isinstance(project_dependencies, list):
                    dependencies.update(
                        item
                        for item in project_dependencies
                        if isinstance(item, str) and item.strip()
                    )
            build = data.get("build-system")
            if isinstance(build, dict):
                build_requires = build.get("requires")
                if isinstance(build_requires, list):
                    for item in build_requires:
                        if isinstance(item, str) and item.strip():
                            dependencies.add(item.strip())

        setup_cfg = root / "setup.cfg"
        if setup_cfg.is_file():
            try:
                for line in setup_cfg.read_text(encoding="utf-8").splitlines():
                    stripped = line.strip()
                    if re.match(r"(?i)^name\s*=", stripped):
                        value = stripped.split("=", 1)[1].strip()
                        project_name = project_name or (value or None)
                    elif re.match(r"(?i)^version\s*=", stripped):
                        value = stripped.split("=", 1)[1].strip()
                        version = version or (value or None)
            except (OSError, UnicodeDecodeError):
                raise SyncError(
                    ErrorCode.FILE_READ_FAILED,
                    "Unable to read setup.cfg.",
                    path="setup.cfg",
                ) from None

        setup_py = root / "setup.py"
        if setup_py.is_file():
            try:
                tree = ast.parse(setup_py.read_text(encoding="utf-8"), str(setup_py))
            except (OSError, UnicodeDecodeError, SyntaxError) as error:
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "Unable to parse setup.py statically.",
                    path="setup.py",
                ) from error
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for keyword in node.keywords:
                    if keyword.arg not in {"name", "version"}:
                        continue
                    if isinstance(keyword.value, ast.Constant):
                        value = keyword.value.value
                        if isinstance(value, str) and value.strip():
                            if keyword.arg == "name":
                                project_name = project_name or value.strip()
                            else:
                                version = version or value.strip()

        for requirements in sorted(
            (path for path in root.glob("requirements*.txt") if path.is_file()),
            key=lambda path: path.name,
        ):
            try:
                for line in requirements.read_text(encoding="utf-8").splitlines():
                    dependency = line.strip()
                    if dependency and not dependency.startswith("#"):
                        dependencies.add(dependency)
            except (OSError, UnicodeDecodeError):
                raise SyncError(
                    ErrorCode.FILE_READ_FAILED,
                    "Unable to read requirements file.",
                    path=requirements.name,
                ) from None

        if pyproject.is_file():
            configuration_metadata.add("pyproject.toml")
        if setup_cfg.is_file():
            configuration_metadata.add("setup.cfg")
        if setup_py.is_file():
            configuration_metadata.add("setup.py")

        return (
            project_name,
            version,
            tuple(sorted(dependencies)) or None,
            tuple(sorted(configuration_metadata)),
        )
