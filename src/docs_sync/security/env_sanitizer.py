"""Extract environment-variable names without retaining their values."""

from __future__ import annotations

import re
import tokenize
from collections.abc import Iterable
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES

_NAME = r"[A-Za-z_][A-Za-z0-9_]*"
_ENV_ASSIGNMENT = re.compile(rf"^\s*(?:export\s+)?(?P<name>{_NAME})\s*=")
_GETENV_CALL = re.compile(
    rf"""\b(?:os\.)?getenv\s*\(\s*(['"])({_NAME})\1"""
)
_ENVIRON_GET_CALL = re.compile(rf"""\bos\.environ\.get\s*\(\s*(['"])({_NAME})\1""")
_ENVIRON_INDEX = re.compile(rf"""\bos\.environ\s*\[\s*(['"])({_NAME})\1\s*\]""")
_ROBOT_ENV = re.compile(rf"%\{{({_NAME})\}}")


class EnvironmentVariableSanitizer:
    """Extract names from supported environment files and source comments.

    Environment values are consumed one line at a time and are never returned
    or stored on this object.
    """

    def extract_env_file(self, path: Path) -> tuple[str, ...]:
        if not self._check_file(path):
            return ()
        names: set[str] = set()
        try:
            with path.open("r", encoding="utf-8") as environment_file:
                for line in environment_file:
                    assignment = _ENV_ASSIGNMENT.match(line)
                    if assignment:
                        names.add(assignment.group("name"))
                    elif line.lstrip().startswith("#"):
                        names.update(self._names_in_comment(line))
        except FileNotFoundError:
            return ()
        except UnicodeError:
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                "Environment file is not valid UTF-8.",
                path=str(path),
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to read environment file: {reason}",
                path=str(path),
            ) from None
        return tuple(sorted(names))

    def extract_from_comment_lines(
        self, comments: Iterable[str]
    ) -> tuple[str, ...]:
        names: set[str] = set()
        for comment in comments:
            if not isinstance(comment, str):
                raise TypeError("Comment lines must be strings.")
            names.update(self._names_in_comment(comment))
        return tuple(sorted(names))

    def extract_python_comments(self, path: Path) -> tuple[str, ...]:
        if not self._check_file(path):
            return ()
        names: set[str] = set()
        try:
            with tokenize.open(path) as source:
                for token in tokenize.generate_tokens(source.readline):
                    if token.type == tokenize.COMMENT:
                        names.update(self._names_in_comment(token.string))
        except FileNotFoundError:
            return ()
        except (OSError, UnicodeError):
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                "Unable to read Python source comments.",
                path=str(path),
            ) from None
        except (IndentationError, LookupError, SyntaxError, tokenize.TokenError):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Unable to tokenize Python source comments.",
                path=str(path),
            ) from None
        return tuple(sorted(names))

    def extract_robot_comments(self, path: Path) -> tuple[str, ...]:
        if not self._check_file(path):
            return ()
        names: set[str] = set()
        try:
            with path.open("r", encoding="utf-8") as source:
                for line in source:
                    if line.lstrip().startswith("#"):
                        names.update(self._names_in_comment(line))
        except FileNotFoundError:
            return ()
        except UnicodeError:
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                "Robot Framework source is not valid UTF-8.",
                path=str(path),
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to read Robot Framework comments: {reason}",
                path=str(path),
            ) from None
        return tuple(sorted(names))

    def extract_configuration_comments(self, path: Path) -> tuple[str, ...]:
        if not self._check_file(path):
            return ()
        names: set[str] = set()
        try:
            with path.open("r", encoding="utf-8") as source:
                for line in source:
                    stripped = line.lstrip()
                    if stripped.startswith("#"):
                        names.update(self._names_in_comment(stripped))
                    elif stripped.startswith(";"):
                        names.update(self._names_in_comment("#" + stripped[1:]))
        except UnicodeError:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Configuration file comments are not valid UTF-8.",
                path=str(path),
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to read configuration comments: {reason}",
                path=str(path),
            ) from None
        return tuple(sorted(names))

    @staticmethod
    def _names_in_comment(comment: str) -> set[str]:
        content = comment.lstrip()
        if content.startswith("#"):
            content = content[1:].lstrip()

        names: set[str] = set()
        assignment = _ENV_ASSIGNMENT.match(content)
        has_lookup = any(
            pattern.search(content)
            for pattern in (_GETENV_CALL, _ENVIRON_GET_CALL, _ENVIRON_INDEX)
        )
        assignment_value = content[assignment.end() :] if assignment else ""
        if assignment and not (
            has_lookup
            and re.search(r"\b(?:os\.)?(?:getenv|environ)\b", assignment_value)
        ):
            names.add(assignment.group("name"))
        for pattern in (_GETENV_CALL, _ENVIRON_GET_CALL, _ENVIRON_INDEX):
            names.update(match.group(2) for match in pattern.finditer(content))
        names.update(match.group(1) for match in _ROBOT_ENV.finditer(content))
        return names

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
                f"Unable to inspect input file: {reason}",
                path=str(path),
            ) from None
        if size > MAX_INPUT_FILE_SIZE_BYTES:
            raise SyncError(
                ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                f"Input file exceeds the {MAX_INPUT_FILE_SIZE_BYTES}-byte limit.",
                path=str(path),
            )
        return True
