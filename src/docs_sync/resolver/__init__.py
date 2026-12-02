"""Repository input resolution components."""

from docs_sync.resolver.github_client import GitHubClient, GitHubReference
from docs_sync.resolver.input_resolver import InputResolver, ResolvedRepository

__all__ = [
    "GitHubClient",
    "GitHubReference",
    "InputResolver",
    "ResolvedRepository",
]
