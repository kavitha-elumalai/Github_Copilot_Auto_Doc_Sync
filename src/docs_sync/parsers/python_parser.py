"""Static extraction of public Python functions and route declarations."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.limits import MAX_INPUT_FILE_SIZE_BYTES

_HTTP_METHODS = {
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "options",
    "head",
    "trace",
}


@dataclass(frozen=True, slots=True)
class PythonParseResult:
    functions: tuple[str, ...] = ()
    routes: tuple[str, ...] = ()


class PythonParser:
    """Parse Python syntax without importing or executing modules."""

    def parse(self, path: Path) -> PythonParseResult:
        return self.parse_file(path)

    def parse_file(self, path: Path) -> PythonParseResult:
        if not isinstance(path, Path):
            raise TypeError("Python source path must be a Path.")
        if not self._check_file(path):
            return PythonParseResult()

        try:
            source = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return PythonParseResult()
        except UnicodeDecodeError:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Python source is not valid UTF-8.",
                path=str(path),
            ) from None
        except OSError as error:
            reason = error.strerror or "I/O error"
            raise SyncError(
                ErrorCode.FILE_READ_FAILED,
                f"Unable to read Python source: {reason}",
                path=str(path),
            ) from None

        if "\x00" in source:
            raise SyncError(
                ErrorCode.REQUIRED_FILE_UNSUPPORTED,
                "Python source is binary or contains unsupported null bytes.",
                path=str(path),
            )

        try:
            tree = ast.parse(source, filename=str(path), type_comments=True)
        except SyntaxError as error:
            safe_detail = error.msg.replace("\n", " ").strip()
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                f"Unable to parse Python source: {safe_detail}",
                path=str(path),
            ) from None
        except (MemoryError, RecursionError):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "Python syntax tree could not be parsed safely.",
                path=str(path),
            ) from None

        functions: set[str] = set()
        routes: set[str] = set()

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    functions.add(node.name)
                routes.update(self._routes_from_decorators(node.decorator_list))
            elif isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if not child.name.startswith("_"):
                            functions.add(child.name)
                        routes.update(
                            self._routes_from_decorators(child.decorator_list)
                        )

        return PythonParseResult(
            functions=tuple(sorted(functions)),
            routes=tuple(sorted(routes)),
        )

    @classmethod
    def _routes_from_decorators(
        cls, decorators: list[ast.expr]
    ) -> set[str]:
        routes: set[str] = set()
        for decorator in decorators:
            if not isinstance(decorator, ast.Call):
                continue
            attribute = cls._decorator_attribute(decorator.func)
            if attribute is None:
                continue
            if attribute != "route" and attribute not in _HTTP_METHODS:
                continue
            if not decorator.args:
                continue
            path = cls._literal_string(decorator.args[0])
            if path is None:
                continue

            if attribute == "route":
                methods = cls._literal_methods(decorator)
                if not methods:
                    methods = ("GET",)
            else:
                methods = (attribute.upper(),)

            for method in methods:
                routes.add(f"{method} {path}")
        return routes

    @staticmethod
    def _decorator_attribute(node: ast.expr) -> str | None:
        if isinstance(node, ast.Attribute):
            return node.attr.lower()
        if isinstance(node, ast.Name):
            return node.id.lower()
        return None

    @staticmethod
    def _literal_string(node: ast.expr) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value.strip()
            return value if value else None
        if isinstance(node, ast.JoinedStr):
            return None
        return None

    @classmethod
    def _literal_methods(cls, call: ast.Call) -> tuple[str, ...]:
        for keyword in call.keywords:
            if keyword.arg != "methods":
                continue
            if not isinstance(keyword.value, (ast.List, ast.Tuple, ast.Set)):
                return ()
            methods: set[str] = set()
            for element in keyword.value.elts:
                method = cls._literal_string(element)
                if method is None:
                    return ()
                normalized = method.upper()
                if normalized not in {
                    "GET",
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                    "OPTIONS",
                    "HEAD",
                    "TRACE",
                }:
                    return ()
                methods.add(normalized)
            return tuple(sorted(methods))
        return ()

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
                f"Unable to inspect Python source: {reason}",
                path=str(path),
            ) from None
        if size > MAX_INPUT_FILE_SIZE_BYTES:
            raise SyncError(
                ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                "Python source exceeds the 16 MiB input limit.",
                path=str(path),
            )
        return True
