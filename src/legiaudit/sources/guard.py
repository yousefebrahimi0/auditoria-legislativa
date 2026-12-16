"""PGDL and Tribunal Constitucional texts are never stored."""

from __future__ import annotations

from urllib.parse import urlparse

COMPARE_ONLY_SOURCES = frozenset({"pgdl", "tc"})
COMPARE_ONLY_HOSTS = frozenset(
    {
        "pgdlisboa.pt",
        "www.pgdlisboa.pt",
        "tribunalconstitucional.pt",
        "www.tribunalconstitucional.pt",
    }
)


class CompareOnlyError(RuntimeError):
    """Raised when code tries to persist a compare-only source."""


def _host_blocked(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if host in COMPARE_ONLY_HOSTS:
        return True
    return any(host.endswith("." + blocked) for blocked in COMPARE_ONLY_HOSTS)


def assert_may_store(source: str, url: str) -> None:
    if source.lower() in COMPARE_ONLY_SOURCES or _host_blocked(url):
        raise CompareOnlyError(
            f"Refusing to store {source} ({url}). PGDL and Tribunal Constitucional "
            "pages are compare-only and must not be written to git or to object storage."
        )
