"""PGDL and Tribunal Constitucional text must not be stored or committed."""

from pathlib import Path

from legiaudit.paths import repo_root
from legiaudit.sources.guard import COMPARE_ONLY_HOSTS, CompareOnlyError, assert_may_store

ALLOWED = {
    Path("src/legiaudit/sources/guard.py"),
    Path("src/legiaudit/sources/pgdl/__init__.py"),
    Path("src/legiaudit/sources/tc/__init__.py"),
    Path("config/sources.yml"),
    Path("README.md"),
    Path("METHODOLOGY.md"),
    Path("CONTRIBUTING.md"),
    Path("tests/test_compare_only.py"),
    Path("tests/test_storage.py"),
}


def test_guard_rejects_compare_only_urls():
    try:
        assert_may_store("pgdl", "https://www.pgdlisboa.pt/leis/x")
    except CompareOnlyError:
        pass
    else:
        raise AssertionError("pgdl was stored")
    try:
        assert_may_store("dre", "https://www.tribunalconstitucional.pt/tc/acordaos/1.html")
    except CompareOnlyError:
        pass
    else:
        raise AssertionError("tc host was stored")
    assert_may_store("dre", "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475")


def test_committed_tree_does_not_store_compare_only_text():
    root = repo_root()
    offenders = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in {".git", ".venv", ".local", "__pycache__"} for part in relative.parts):
            continue
        if relative in ALLOWED or relative.suffix in {".pyc"}:
            continue
        # Schemas and lean must not mention the hosts. Data must not either.
        if relative.parts[0] not in {"data", "schemas", "lean", "reports", "src"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        for host in COMPARE_ONLY_HOSTS:
            if host in text:
                offenders.append(f"{relative} contains {host}")
    assert offenders == []
