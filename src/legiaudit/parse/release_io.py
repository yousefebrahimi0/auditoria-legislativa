"""Read a frozen corpus release without writing into its directory.

``SHA256SUMS`` is checked before any shard is opened. Members are streamed
from the tar.xz archives.
"""

from __future__ import annotations

import hashlib
import json
import re
import tarfile
from collections.abc import Iterator
from pathlib import Path

import zstandard as zstd

_SUM_LINE = re.compile(r"^([0-9a-fA-F]{64}) (\*| )(.+)$")
_MAX_MEMBER = 64 * 1024 * 1024


class ReleaseError(RuntimeError):
    pass


def verify_sha256sums(release_dir: Path) -> dict[str, str]:
    """Hash every file listed in ``SHA256SUMS``. Return digest of that file and of ``RELEASE.json``."""
    root = release_dir.resolve()
    sums_path = root / "SHA256SUMS"
    if not sums_path.is_file():
        raise ReleaseError(f"{sums_path} is missing")
    text = sums_path.read_text(encoding="utf-8")
    checked = 0
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        match = _SUM_LINE.match(line)
        if match is None:
            raise ReleaseError(f"SHA256SUMS:{number} is not a sha256sum line")
        rel = match.group(3)
        if rel == "SHA256SUMS" or rel.startswith("/") or ".." in rel.split("/"):
            raise ReleaseError(f"SHA256SUMS:{number} has an unsafe path {rel!r}")
        path = root / rel
        if not path.is_file():
            raise ReleaseError(f"SHA256SUMS lists {rel} but the file is missing")
        actual = _sha256_file(path)
        if actual != match.group(1).lower():
            raise ReleaseError(f"SHA256SUMS mismatch for {rel}")
        checked += 1
    if checked == 0:
        raise ReleaseError("SHA256SUMS is empty")
    release_json = root / "RELEASE.json"
    if not release_json.is_file():
        raise ReleaseError("RELEASE.json is missing")
    return {
        "sha256sums": _sha256_file(sums_path),
        "release_json": _sha256_file(release_json),
        "files": str(checked),
    }


def load_release(release_dir: Path) -> dict:
    return json.loads((release_dir / "RELEASE.json").read_text(encoding="utf-8"))


def iter_members(release_dir: Path, prefix: str) -> Iterator[tuple[str, bytes]]:
    """Yield ``(member name, decompressed bytes)`` for ``acts/`` or ``relations/``."""
    release = load_release(release_dir)
    shards = release.get("shards")
    if not isinstance(shards, list):
        raise ReleaseError("RELEASE.json has no shards")
    decompressor = zstd.ZstdDecompressor()
    for shard in shards:
        rel = shard.get("path") if isinstance(shard, dict) else None
        if not isinstance(rel, str):
            continue
        path = release_dir / rel
        with tarfile.open(path, "r:xz") as archive:
            for member in archive:
                if not member.isfile():
                    continue
                name = member.name[2:] if member.name.startswith("./") else member.name
                if not name.startswith(prefix):
                    continue
                if member.size > _MAX_MEMBER:
                    raise ReleaseError(f"{name} is larger than {_MAX_MEMBER} bytes")
                handle = archive.extractfile(member)
                if handle is None:
                    raise ReleaseError(f"{name} has no content")
                payload = decompressor.decompress(handle.read(), max_output_size=_MAX_MEMBER)
                yield name, payload


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
