"""Read-only, rate-limit-aware GitHub reference resolution."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Protocol
from urllib.parse import quote

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ReferenceType

_GITHUB_API = "https://api.github.com"
_SHA = re.compile(r"[0-9a-fA-F]{7,64}\Z")
_MAX_API_RESPONSE_BYTES = 1024 * 1024


@dataclass(frozen=True, slots=True)
class GitHubReference:
    """Immutable SHA and trusted GitHub repository URL for a resolved ref."""

    revision: str
    clone_url: str


class _HttpResponse(Protocol):
    status: int
    headers: Mapping[str, str]

    def read(self, size: int = -1) -> bytes: ...

    def __enter__(self) -> _HttpResponse: ...

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None: ...


class GitHubClient:
    """Resolve repository references using only read-only API requests."""

    def __init__(
        self,
        token: str | None = None,
        *,
        opener: Callable[..., _HttpResponse] | None = None,
        sleeper: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        wall_time: Callable[[], float] = time.time,
        timeout_seconds: float = 10.0,
        retry_deadline_seconds: float = 30.0,
    ) -> None:
        if timeout_seconds <= 0 or retry_deadline_seconds <= 0:
            raise ValueError("GitHub request timeouts must be greater than zero.")
        if token is not None and not isinstance(token, str):
            raise TypeError("GitHub token must be a string or None.")
        if token is not None and (
            not token.isascii()
            or any(ord(character) < 32 or ord(character) == 127 for character in token)
        ):
            raise ValueError("GitHub token contains unsupported characters.")
        self._token = token.strip() if token and token.strip() else None
        self._opener = opener or urllib.request.urlopen
        self._sleeper = sleeper
        self._monotonic = monotonic
        self._wall_time = wall_time
        self._timeout_seconds = timeout_seconds
        self._retry_deadline_seconds = retry_deadline_seconds

    def resolve_reference(
        self,
        owner: str,
        repository: str,
        reference_type: ReferenceType,
        reference: str | None,
    ) -> GitHubReference:
        if reference_type is ReferenceType.WORKING_TREE:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "GitHub input requires a branch, commit, or pull-request-head reference.",
                reference=reference,
            )
        if reference_type is ReferenceType.BRANCH and not reference:
            raise self._reference_error(reference)
        if reference_type is ReferenceType.COMMIT and (
            not reference or not _SHA.fullmatch(reference)
        ):
            raise self._reference_error(reference)
        if reference_type is ReferenceType.PULL_REQUEST_HEAD and (
            not reference
            or len(reference) > 20
            or not reference.isdecimal()
            or not any(character != "0" for character in reference)
        ):
            raise self._reference_error(reference)
        if not isinstance(reference_type, ReferenceType):
            raise self._reference_error(reference)

        repository_path = (
            f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}"
        )
        self._get_json(
            repository_path,
            not_found_code=ErrorCode.ACCESS_DENIED,
            not_found_message="GitHub repository was not found or is inaccessible.",
        )

        if reference_type is ReferenceType.BRANCH:
            endpoint = f"{repository_path}/branches/{quote(reference, safe='')}"
            response = self._get_json(
                endpoint,
                not_found_code=ErrorCode.REFERENCE_RESOLUTION_FAILED,
                not_found_message="GitHub branch reference was not found.",
                reference=reference,
            )
            sha = self._nested_string(response, "commit", "sha", reference)
        elif reference_type is ReferenceType.COMMIT:
            response = self._get_json(
                f"{repository_path}/commits/{quote(reference, safe='')}",
                not_found_code=ErrorCode.REFERENCE_RESOLUTION_FAILED,
                not_found_message="GitHub commit reference was not found.",
                reference=reference,
            )
            sha = self._string_field(response, "sha", reference)
        elif reference_type is ReferenceType.PULL_REQUEST_HEAD:
            response = self._get_json(
                f"{repository_path}/pulls/{quote(reference, safe='')}",
                not_found_code=ErrorCode.REFERENCE_RESOLUTION_FAILED,
                not_found_message="GitHub pull request head was not found.",
                reference=reference,
            )
            head = response.get("head")
            if not isinstance(head, Mapping):
                raise SyncError(
                    ErrorCode.PARSING_FAILED,
                    "GitHub response is missing pull request head metadata.",
                    reference=reference,
                )
            sha = self._string_field(head, "sha", reference)
            head_repository = head.get("repo")
            if not isinstance(head_repository, Mapping):
                raise SyncError(
                    ErrorCode.REFERENCE_RESOLUTION_FAILED,
                    "Pull request head repository is unavailable.",
                    reference=reference,
                )
            clone_url = self._repository_clone_url(head_repository, reference)
        else:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                "GitHub input requires a branch, commit, or pull-request-head reference.",
                reference=reference,
            )

        if not _SHA.fullmatch(sha):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "GitHub returned an invalid commit identifier.",
                reference=reference,
            )
        if reference_type is not ReferenceType.PULL_REQUEST_HEAD:
            clone_url = f"https://github.com/{owner}/{repository}.git"
        return GitHubReference(revision=sha, clone_url=clone_url)

    @property
    def token_for_git(self) -> str | None:
        """Return the credential for Git transport; callers must not log it."""
        return self._token

    def _get_json(
        self,
        endpoint: str,
        *,
        not_found_code: ErrorCode,
        not_found_message: str,
        reference: str | None = None,
    ) -> Mapping[str, object]:
        url = f"{_GITHUB_API}{endpoint}"
        request = urllib.request.Request(
            url,
            headers=self._headers(),
            method="GET",
        )
        deadline = self._monotonic() + self._retry_deadline_seconds
        last_status: int | None = None
        last_failure_was_rate_limit = False
        last_retry_delay = 0.0

        for attempt in range(1, 4):
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                break
            try:
                response = self._opener(
                    request,
                    timeout=min(self._timeout_seconds, remaining),
                )
                with response:
                    payload = response.read(_MAX_API_RESPONSE_BYTES + 1)
                    status = response.status
                    if status >= 400:
                        self._handle_http_status(
                            status,
                            response.headers,
                            not_found_code,
                            not_found_message,
                            reference,
                        )
                if len(payload) > _MAX_API_RESPONSE_BYTES:
                    raise SyncError(
                        ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                        "GitHub API response exceeds the metadata size limit.",
                        reference=reference,
                    )
                try:
                    result = json.loads(payload.decode("utf-8"))
                except (UnicodeError, json.JSONDecodeError):
                    raise SyncError(
                        ErrorCode.PARSING_FAILED,
                        "GitHub returned invalid JSON metadata.",
                        reference=reference,
                    ) from None
                if not isinstance(result, Mapping):
                    raise SyncError(
                        ErrorCode.PARSING_FAILED,
                        "GitHub returned invalid reference metadata.",
                        reference=reference,
                    )
                return result
            except urllib.error.HTTPError as error:
                headers = error.headers or {}
                status = error.code
                last_status = status
                if status in (403, 429) and self._is_rate_limited(status, headers):
                    last_failure_was_rate_limit = True
                    delay = self._retry_delay(headers, attempt)
                    last_retry_delay = delay
                    if attempt == 3:
                        break
                    self._wait_or_exhaust(
                        delay, deadline, reference, rate_limit=True
                    )
                    continue
                if status >= 500:
                    last_status = status
                    last_failure_was_rate_limit = False
                    if attempt == 3:
                        break
                    self._wait_or_exhaust(
                        float(2 ** (attempt - 1)),
                        deadline,
                        reference,
                        rate_limit=False,
                    )
                    continue
                self._handle_http_status(
                    status,
                    headers,
                    not_found_code,
                    not_found_message,
                    reference,
                )
            except (urllib.error.URLError, TimeoutError, OSError):
                last_status = None
                last_failure_was_rate_limit = False
                if attempt == 3:
                    break
                delay = float(2 ** (attempt - 1))
                self._wait_or_exhaust(
                    delay, deadline, reference, rate_limit=False
                )
                continue

        if last_failure_was_rate_limit:
            retry_detail = (
                f"retry after {max(1, int(round(last_retry_delay)))} seconds."
                if last_retry_delay > 0
                else "retry later."
            )
            raise SyncError(
                ErrorCode.RATE_LIMIT_EXHAUSTED,
                f"GitHub rate limit exhausted after three attempts; {retry_detail}",
                reference=reference,
            )
        status_detail = (
            f"HTTP {last_status}" if last_status is not None else "network failure"
        )
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            f"GitHub request failed after bounded retries ({status_detail}).",
            reference=reference,
        )

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-copilot-auto-doc-sync",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _handle_http_status(
        self,
        status: int,
        headers: Mapping[str, str],
        not_found_code: ErrorCode,
        not_found_message: str,
        reference: str | None,
    ) -> None:
        if status == 401:
            raise SyncError(
                ErrorCode.AUTHENTICATION_FAILED,
                "GitHub rejected the supplied credentials.",
                reference=reference,
            )
        if status == 404:
            raise SyncError(not_found_code, not_found_message, reference=reference)
        if status == 403:
            if self._is_rate_limited(status, headers):
                delay = self._retry_delay(headers, 1)
                raise SyncError(
                    ErrorCode.RATE_LIMIT_EXHAUSTED,
                    f"GitHub rate limit exhausted; retry after {int(delay)} seconds.",
                    reference=reference,
                )
            raise SyncError(
                ErrorCode.ACCESS_DENIED,
                "GitHub denied repository access.",
                reference=reference,
            )
        if status == 429:
            delay = self._retry_delay(headers, 1)
            retry_detail = (
                f"retry after {max(1, int(round(delay)))} seconds."
                if delay > 0
                else "retry later."
            )
            raise SyncError(
                ErrorCode.RATE_LIMIT_EXHAUSTED,
                f"GitHub rate limit exhausted; {retry_detail}",
                reference=reference,
            )
        if status == 422 and not_found_code is ErrorCode.REFERENCE_RESOLUTION_FAILED:
            raise SyncError(
                ErrorCode.REFERENCE_RESOLUTION_FAILED,
                not_found_message,
                reference=reference,
            )
        if status >= 500:
            raise urllib.error.URLError(f"GitHub server returned HTTP {status}.")
        raise SyncError(
            ErrorCode.INPUT_RESOLUTION_FAILED,
            f"GitHub request failed with HTTP {status}.",
            reference=reference,
        )

    def _is_rate_limited(self, status: int, headers: Mapping[str, str]) -> bool:
        return status == 429 or (
            status == 403
            and (
                headers.get("X-RateLimit-Remaining") == "0"
                or "Retry-After" in headers
            )
        )

    def _retry_delay(self, headers: Mapping[str, str], attempt: int) -> float:
        retry_after = headers.get("Retry-After")
        if retry_after:
            try:
                return max(0.0, float(retry_after))
            except ValueError:
                try:
                    retry_time = parsedate_to_datetime(retry_after)
                    if retry_time.tzinfo is None:
                        retry_time = retry_time.replace(tzinfo=timezone.utc)
                    return max(0.0, retry_time.timestamp() - self._wall_time())
                except (TypeError, ValueError, OverflowError):
                    pass
        reset_time = headers.get("X-RateLimit-Reset")
        if reset_time:
            try:
                return max(0.0, float(reset_time) - self._wall_time())
            except ValueError:
                pass
        return float(2 ** (attempt - 1))

    def _wait_or_exhaust(
        self,
        delay: float,
        deadline: float,
        reference: str | None,
        *,
        rate_limit: bool,
    ) -> None:
        remaining = deadline - self._monotonic()
        if delay > remaining:
            if rate_limit:
                raise SyncError(
                    ErrorCode.RATE_LIMIT_EXHAUSTED,
                    "GitHub rate limit exhausted; "
                    f"retry after {max(1, int(round(delay)))} seconds, "
                    "outside the bounded window.",
                    reference=reference,
                )
            raise SyncError(
                ErrorCode.INPUT_RESOLUTION_FAILED,
                "GitHub retry delay exceeds the bounded request window.",
                reference=reference,
            )
        if delay > 0:
            self._sleeper(delay)

    @staticmethod
    def _nested_string(
        response: Mapping[str, object],
        outer_key: str,
        inner_key: str,
        reference: str | None,
    ) -> str:
        nested = response.get(outer_key)
        if not isinstance(nested, Mapping):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "GitHub response is missing required reference metadata.",
                reference=reference,
            )
        return GitHubClient._string_field(nested, inner_key, reference)

    @staticmethod
    def _string_field(
        response: Mapping[str, object], key: str, reference: str | None
    ) -> str:
        value = response.get(key)
        if not isinstance(value, str) or not value:
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "GitHub response is missing required reference metadata.",
                reference=reference,
            )
        return value

    @staticmethod
    def _repository_clone_url(
        repository: Mapping[str, object], reference: str | None
    ) -> str:
        full_name = repository.get("full_name")
        if not isinstance(full_name, str):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "GitHub response is missing pull request repository metadata.",
                reference=reference,
            )
        parts = full_name.split("/")
        if (
            len(parts) != 2
            or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts)
            or any(part in (".", "..") for part in parts)
        ):
            raise SyncError(
                ErrorCode.PARSING_FAILED,
                "GitHub returned an invalid pull request repository identifier.",
                reference=reference,
            )
        owner, repository_name = parts
        return f"https://github.com/{owner}/{repository_name}.git"

    @staticmethod
    def _reference_error(reference: str | None) -> SyncError:
        return SyncError(
            ErrorCode.REFERENCE_RESOLUTION_FAILED,
            "Invalid GitHub repository reference.",
            reference=reference,
        )
