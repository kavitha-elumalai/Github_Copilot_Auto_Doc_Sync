import json
import urllib.error
from email.message import Message

import pytest

from docs_sync.errors import ErrorCode, SyncError
from docs_sync.models import ReferenceType
from docs_sync.resolver.github_client import GitHubClient

_SHA = "a" * 40


class _Response:
    def __init__(self, value, status=200, headers=None):
        self.status = status
        self.headers = headers or {}
        self._payload = json.dumps(value).encode("utf-8")

    def read(self, size=-1):
        return self._payload if size < 0 else self._payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return None


def _http_error(status, headers=None):
    response_headers = Message()
    for key, value in (headers or {}).items():
        response_headers[key] = value
    return urllib.error.HTTPError(
        "https://api.github.com/repos/org/project",
        status,
        "HTTP error",
        response_headers,
        None,
    )


def test_branch_resolution_uses_read_only_api_and_protected_auth_header():
    requests = []
    responses = [
        _Response({"full_name": "org/project"}),
        _Response({"commit": {"sha": _SHA}}),
    ]

    def opener(request, timeout):
        requests.append((request, timeout))
        return responses.pop(0)

    resolved = GitHubClient(token="private-token", opener=opener).resolve_reference(
        "org", "project", ReferenceType.BRANCH, "feature/docs"
    )

    assert resolved.revision == _SHA
    assert resolved.clone_url == "https://github.com/org/project.git"
    assert len(requests) == 2
    assert requests[0][0].get_method() == "GET"
    assert requests[0][0].get_header("Authorization") == "Bearer private-token"
    assert "private-token" not in requests[0][0].full_url
    assert requests[1][0].full_url.endswith("/branches/feature%2Fdocs")


def test_pull_request_head_resolves_to_immutable_sha():
    responses = [
        _Response({"full_name": "org/project"}),
        _Response(
            {
                "head": {
                    "sha": _SHA,
                    "repo": {"full_name": "contributor/project-fork"},
                }
            }
        ),
    ]

    def opener(request, timeout):
        return responses.pop(0)

    resolved = GitHubClient(opener=opener).resolve_reference(
        "org", "project", ReferenceType.PULL_REQUEST_HEAD, "42"
    )

    assert resolved.revision == _SHA
    assert resolved.clone_url == "https://github.com/contributor/project-fork.git"


def test_invalid_credentials_are_not_retried():
    calls = []

    def opener(request, timeout):
        calls.append(request)
        raise _http_error(401)

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=opener, sleeper=lambda delay: None).resolve_reference(
            "org", "private", ReferenceType.BRANCH, "main"
        )

    assert error.value.code is ErrorCode.AUTHENTICATION_FAILED
    assert len(calls) == 1
    assert "private-token" not in str(error.value)


def test_unavailable_private_repository_is_access_denied():
    def opener(request, timeout):
        raise _http_error(404)

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=opener).resolve_reference(
            "org", "private", ReferenceType.BRANCH, "main"
        )

    assert error.value.code is ErrorCode.ACCESS_DENIED


def test_missing_branch_is_a_reference_resolution_error():
    responses = [_Response({"full_name": "org/project"})]

    def opener(request, timeout):
        if responses:
            return responses.pop(0)
        raise _http_error(404)

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=opener).resolve_reference(
            "org", "project", ReferenceType.BRANCH, "missing"
        )

    assert error.value.code is ErrorCode.REFERENCE_RESOLUTION_FAILED
    assert error.value._reference == "missing"


def test_rate_limit_retries_at_most_three_times():
    calls = []
    delays = []

    def opener(request, timeout):
        calls.append(request)
        raise _http_error(403, {"X-RateLimit-Remaining": "0", "Retry-After": "0"})

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=opener, sleeper=delays.append).resolve_reference(
            "org", "project", ReferenceType.BRANCH, "main"
        )

    assert error.value.code is ErrorCode.RATE_LIMIT_EXHAUSTED
    assert len(calls) == 3


def test_retry_after_is_honored_for_rate_limited_request():
    calls = []
    delays = []
    responses = [
        _http_error(429, {"Retry-After": "2"}),
        _Response({"full_name": "org/project"}),
        _Response({"commit": {"sha": _SHA}}),
    ]

    def opener(request, timeout):
        calls.append(request)
        result = responses.pop(0)
        if isinstance(result, urllib.error.HTTPError):
            raise result
        return result

    resolved = GitHubClient(opener=opener, sleeper=delays.append).resolve_reference(
        "org", "project", ReferenceType.BRANCH, "main"
    )

    assert resolved.revision == _SHA
    assert delays == [2.0]
    assert len(calls) == 3


def test_retry_after_beyond_deadline_fails_without_sleeping():
    calls = []

    def opener(request, timeout):
        calls.append(request)
        raise _http_error(429, {"Retry-After": "10"})

    with pytest.raises(SyncError) as error:
        GitHubClient(
            opener=opener,
            sleeper=lambda delay: pytest.fail("Retry delay should be bounded."),
            retry_deadline_seconds=1,
        ).resolve_reference("org", "project", ReferenceType.BRANCH, "main")

    assert error.value.code is ErrorCode.RATE_LIMIT_EXHAUSTED
    assert "retry after 10 seconds" in error.value._message
    assert len(calls) == 1


def test_transient_server_failure_is_retried():
    calls = []
    responses = [
        _http_error(503),
        _Response({"full_name": "org/project"}),
        _Response({"commit": {"sha": _SHA}}),
    ]

    def opener(request, timeout):
        calls.append(request)
        result = responses.pop(0)
        if isinstance(result, urllib.error.HTTPError):
            raise result
        return result

    resolved = GitHubClient(opener=opener, sleeper=lambda delay: None).resolve_reference(
        "org", "project", ReferenceType.BRANCH, "main"
    )

    assert resolved.revision == _SHA
    assert len(calls) == 3


def test_invalid_pull_request_reference_is_rejected_before_api_call():
    called = False

    def opener(request, timeout):
        nonlocal called
        called = True
        return _Response({})

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=opener).resolve_reference(
            "org", "project", ReferenceType.PULL_REQUEST_HEAD, "0"
        )

    assert error.value.code is ErrorCode.REFERENCE_RESOLUTION_FAILED
    assert not called


def test_oversized_github_metadata_response_is_rejected():
    class LargeResponse(_Response):
        def read(self, size=-1):
            return b"x" * size

    with pytest.raises(SyncError) as error:
        GitHubClient(opener=lambda request, timeout: LargeResponse({})).resolve_reference(
            "org", "project", ReferenceType.BRANCH, "main"
        )

    assert error.value.code is ErrorCode.RESOURCE_LIMIT_EXCEEDED
