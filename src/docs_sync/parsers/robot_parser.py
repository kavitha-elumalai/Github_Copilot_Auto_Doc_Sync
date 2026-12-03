"""Static extraction of Robot Framework suites and resources."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES
from docs_sync.security.env_sanitizer import EnvironmentVariableSanitizer
from docs_sync.security.metadata_sanitizer import sanitize_metadata_text

_SECTION = re.compile(r"^\s*\*\*\*\s*([^*]+?)\s*\*\*\*\s*$")
_ENVIRONMENT_NAME = re.compile(r"%\{([A-Za-z_][A-Za-z0-9_]*)\}")
_VARIABLE_NAME = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_SECRET_KEYS = re.compile(
    r"(?:password|passwd|secret|token|api[_-]?key|credential)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class RobotParseResult:
    keywords: tuple[str, ...] = ()
    test_cases: tuple[str, ...] = ()
    variables: tuple[str, ...] = ()
    environment_variables: tuple[str, ...] = ()
    configuration_metadata: tuple[str, ...] = ()


class RobotParser:
    """Parse Robot Framework files without executing or importing them."""

    def parse(self, path: Path) -> RobotParseResult:
        return self.parse_file(path)

    def parse_file(self, path: Path) -> RobotParseResult:
        if not isinstance(path, Path):
            raise TypeError("Robot Framework source path must be a Path.")
        if not self._check_file(path):
            return RobotParser.empty_result()

        try:
            source = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return RobotParser.empty_result()
        except UnicodeDecodeError:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Robot Framework source is not valid UTF-8.",
                path=str(path),
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to read Robot Framework source: {reason}",
                path=str(path),
            ) from None

        if "\x00" in source:
            raise SyncError(
                ErrorCode.REQUIRED_FILE_UNSUPPORTED,
                "Robot Framework source is binary or contains unsupported null bytes.",
                path=str(path),
            )

        keywords: set[str] = set()
        test_cases: set[str] = set()
        variables: set[str] = set()
        environment_variables: set[str] = set()
        configuration_metadata: set[str] = set()
        section: str | None = None

        for line in source.splitlines():
            stripped = line.strip()
            section_match = _SECTION.match(line)
            if section_match:
                section = section_match.group(1).strip().lower()
                continue
            if not stripped or stripped.startswith("#"):
                if stripped.startswith("#"):
                    environment_variables.update(
                        EnvironmentVariableSanitizer._names_in_comment(stripped)
                    )
                    environment_variables.update(
                        match.group(1)
                        for match in _ENVIRONMENT_NAME.finditer(stripped)
                    )
                continue
            if "\t" in line and line.lstrip().startswith("#"):
                continue

            if section in {"keywords", "user keywords"}:
                if not stripped.startswith("[") and not line[:1].isspace():
                    keyword = stripped.split("    ", 1)[0].split("\t", 1)[0].strip()
                    if keyword:
                        keywords.add(keyword)
            elif section in {"test cases", "testcases"}:
                if not stripped.startswith("[") and not line[:1].isspace():
                    test_case = stripped.split("    ", 1)[0].split("\t", 1)[0].strip()
                    if test_case:
                        test_cases.add(test_case)
            elif section == "variables":
                variable_match = _VARIABLE_NAME.match(stripped)
                if variable_match:
                    variables.add(variable_match.group(1))
            elif section == "settings":
                if re.match(r"(?i)^Documentation\s+", stripped):
                    continue
                setting = re.match(
                    r"^(Library|Resource|Variables|Suite\s+(?:Setup|Teardown)|"
                    r"Test\s+(?:Setup|Teardown)|Metadata)\s*(.*)$",
                    stripped,
                    re.IGNORECASE,
                )
                if setting:
                    name = " ".join(setting.group(1).split())
                    value = " ".join(setting.group(2).split())
                    safe_value = sanitize_metadata_text(value)
                    if (
                        safe_value
                        and not _SECRET_KEYS.search(value)
                    ):
                        configuration_metadata.add(f"{name}: {safe_value}")

            environment_variables.update(
                match.group(1) for match in _ENVIRONMENT_NAME.finditer(stripped)
            )

        return RobotParseResult(
            keywords=tuple(sorted(keywords)),
            test_cases=tuple(sorted(test_cases)),
            variables=tuple(sorted(variables)),
            environment_variables=tuple(sorted(environment_variables)),
            configuration_metadata=tuple(sorted(configuration_metadata)),
        )

    @staticmethod
    def empty_result() -> RobotParseResult:
        return RobotParseResult()

    @staticmethod
    def _check_file(path: Path) -> bool:
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            return False
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to inspect Robot Framework source: {reason}",
                path=str(path),
            ) from None
        if size > MAX_INPUT_FILE_SIZE_BYTES:
            raise SyncError(
                ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                "Robot Framework source exceeds the 16 MiB input limit.",
                path=str(path),
            )
        return True
