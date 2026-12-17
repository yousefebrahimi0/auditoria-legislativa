"""Check a frozen corpus release directory against its own RELEASE.json.

Expected hashes, sizes and counts are read from that directory. Nothing here is
pinned to one release date.
"""

from __future__ import annotations

import hashlib
import json
import lzma
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from zstandard import ZstdError

from legiaudit.contracts.check import evaluate_stored_acts
from legiaudit.paths import repo_root
from legiaudit.storage.compress import decompress_bytes, sha256_bytes

# 45 MiB. GitHub's file-size limits are binary megabytes, and every file in a
# published release must stay under this cap.
MAX_RELEASE_FILE_BYTES = 45 * 1024 * 1024
# Do not read a pathological file just to hash it. The size check already fails.
_HASH_CEILING = 64 * 1024 * 1024

_SUM_LINE = re.compile(r"^([0-9a-fA-F]{64}) (\*| )(.+)$")
_LFS_FILTER = re.compile(r"filter\s*=\s*lfs\b")
_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass
class ReleaseCheck:
    """Result of verifying one release directory."""

    errors: list[str] = field(default_factory=list)
    acts: int = 0
    files: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors


def verify_release(release_dir: Path, *, repo: Path | None = None) -> ReleaseCheck:
    """Verify ``release_dir``. An empty error list means every check passed.

    ``repo`` is the git checkout scanned for Git LFS attributes. When omitted,
    the checkout that contains this package is used.
    """
    result = ReleaseCheck()
    root = release_dir.resolve()
    if not root.is_dir():
        result.errors.append(f"{release_dir} is not a directory")
        return result

    _reject_lfs(repo if repo is not None else _default_repo(), result)
    files = _collect_files(root, result)
    digests = _hash_files(files, result)
    _check_sha256sums(root, files, digests, result)
    release = _load_release(root, result)
    if release is None:
        return result
    shards = _shard_paths(root, release, result)
    _check_shard_files(shards, digests, result)

    with tempfile.TemporaryDirectory(prefix="legiaudit-release-") as temporary:
        normalized = Path(temporary) / "normalized"
        normalized.mkdir()
        extracted = _extract_shards(shards, normalized, result)
        result.files = len(extracted)
        _check_totals(release, extracted, result)
        manifest_ok = _check_normalized_manifest(root, release, normalized, extracted, result)
        _check_compressed_sidecars(root, release, result)
        if manifest_ok:
            _check_contracts(release, Path(temporary), result)
    return result


def _default_repo() -> Path | None:
    try:
        return repo_root()
    except FileNotFoundError:
        return None


def _reject_lfs(repo: Path | None, result: ReleaseCheck) -> None:
    if repo is None or not repo.is_dir():
        result.errors.append("no repository root to check for Git LFS attributes")
        return
    seen: set[str] = set()
    for path in _gitattributes_files(repo):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            result.errors.append(f"could not read {path}: {exc}")
            continue
        if _LFS_FILTER.search(text):
            _add(result, seen, f"{path} sets a git-lfs filter")
    if not (repo / ".git").exists():
        return
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        result.errors.append(f"git ls-files failed: {detail}")
        return
    paths = [item for item in completed.stdout.split(b"\0") if item]
    if not paths:
        return
    attr = subprocess.run(
        ["git", "check-attr", "--stdin", "-z", "filter"],
        cwd=repo,
        input=b"\0".join(paths) + b"\0",
        capture_output=True,
        check=False,
    )
    if attr.returncode != 0:
        detail = attr.stderr.decode("utf-8", errors="replace").strip()
        result.errors.append(f"git check-attr failed: {detail}")
        return
    parts = attr.stdout.split(b"\0")
    for index in range(0, len(parts) - 2, 3):
        rel = parts[index].decode("utf-8", errors="replace")
        value = parts[index + 2].decode("utf-8", errors="replace")
        if value == "lfs":
            _add(result, seen, f"{rel} has a git-lfs filter attribute")


def _add(result: ReleaseCheck, seen: set[str], message: str) -> None:
    if message not in seen:
        seen.add(message)
        result.errors.append(message)


def _gitattributes_files(repo: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(repo, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = sorted(name for name in dirnames if name != ".git" and not (current / name).is_symlink())
        if ".gitattributes" in filenames:
            path = current / ".gitattributes"
            if not path.is_symlink():
                found.append(path)
    info = repo / ".git" / "info" / "attributes"
    if info.is_file() and not info.is_symlink():
        found.append(info)
    return found


def _collect_files(root: Path, result: ReleaseCheck) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        kept: list[str] = []
        for name in sorted(dirnames):
            path = current / name
            if path.is_symlink():
                result.errors.append(f"symlink directory is not allowed: {_rel(root, path)}")
                continue
            kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            path = current / name
            rel = _rel(root, path)
            if path.is_symlink():
                result.errors.append(f"symlink is not allowed: {rel}")
                continue
            if path.is_file():
                files[rel] = path
    return files


def _hash_files(files: dict[str, Path], result: ReleaseCheck) -> dict[str, str]:
    digests: dict[str, str] = {}
    for rel in sorted(files):
        path = files[rel]
        size = path.stat().st_size
        if size > MAX_RELEASE_FILE_BYTES:
            result.errors.append(
                f"{rel} is {size} bytes and exceeds the {MAX_RELEASE_FILE_BYTES}-byte limit (45 MiB)"
            )
        if size > _HASH_CEILING:
            result.errors.append(f"{rel} was not hashed because it is larger than {_HASH_CEILING} bytes")
            continue
        digests[rel] = _sha256_file(path)
    return digests


def _check_sha256sums(
    root: Path,
    files: dict[str, Path],
    digests: dict[str, str],
    result: ReleaseCheck,
) -> None:
    sums_path = root / "SHA256SUMS"
    if not sums_path.is_file():
        result.errors.append("SHA256SUMS is missing")
        return
    listed: dict[str, str] = {}
    text = sums_path.read_text(encoding="utf-8", errors="replace")
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        match = _SUM_LINE.match(line)
        if match is None:
            result.errors.append(f"SHA256SUMS:{number} is not a sha256sum line")
            continue
        digest = match.group(1).lower()
        safe = _safe_rel(match.group(3))
        if match.group(3) == "SHA256SUMS":
            result.errors.append("SHA256SUMS lists itself")
            continue
        if safe is None:
            result.errors.append(f"SHA256SUMS:{number} has an unsafe path {match.group(3)!r}")
            continue
        if safe in listed:
            result.errors.append(f"SHA256SUMS lists {safe} more than once")
            continue
        listed[safe] = digest
        if safe not in files:
            result.errors.append(f"SHA256SUMS lists {safe} but the file is missing")
            continue
        actual = digests.get(safe)
        if actual is None:
            result.errors.append(f"SHA256SUMS entry {safe} was not hashed")
            continue
        if actual != digest:
            result.errors.append(f"SHA256SUMS mismatch for {safe}: {actual} != {digest}")
    on_disk = {rel for rel in files if rel != "SHA256SUMS"}
    for rel in sorted(on_disk - set(listed)):
        result.errors.append(f"{rel} is in the release but not in SHA256SUMS")


def _load_release(root: Path, result: ReleaseCheck) -> dict | None:
    path = root / "RELEASE.json"
    if not path.is_file():
        result.errors.append("RELEASE.json is missing")
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        result.errors.append(f"RELEASE.json is not JSON: {exc}")
        return None
    if not isinstance(payload, dict):
        result.errors.append("RELEASE.json is not an object")
        return None
    return payload


def _check_shard_files(
    shards: list[tuple[str, Path | None, dict | None]],
    digests: dict[str, str],
    result: ReleaseCheck,
) -> None:
    for label, path, shard in shards:
        if path is None or shard is None:
            continue
        expected_size = _expect_int(shard.get("bytes"), f"{label} bytes", result)
        if expected_size is not None and path.stat().st_size != expected_size:
            result.errors.append(f"{label} is {path.stat().st_size} bytes, RELEASE.json says {expected_size}")
        expected_hash = shard.get("sha256")
        if not isinstance(expected_hash, str) or not _SHA256.fullmatch(expected_hash):
            result.errors.append(f"{label} sha256 is missing or not 64 hex chars")
            continue
        actual = digests.get(label)
        if actual is None:
            result.errors.append(f"{label} was not hashed")
        elif actual != expected_hash.lower():
            result.errors.append(f"{label} sha256 {actual} != RELEASE.json {expected_hash.lower()}")


def _shard_paths(
    root: Path, release: dict, result: ReleaseCheck
) -> list[tuple[str, Path | None, dict | None]]:
    shards = release.get("shards")
    if not isinstance(shards, list) or not shards:
        result.errors.append("RELEASE.json shards is missing or empty")
        return []
    found: list[tuple[str, Path | None, dict | None]] = []
    for index, shard in enumerate(shards):
        label = f"shards[{index}]"
        if not isinstance(shard, dict):
            result.errors.append(f"{label} is not an object")
            found.append((label, None, None))
            continue
        rel = shard.get("path")
        if not isinstance(rel, str) or _safe_rel(rel) is None:
            result.errors.append(f"{label} path is missing or unsafe")
            found.append((label, None, None))
            continue
        path = root / rel
        if not path.is_file():
            result.errors.append(f"{rel} is missing")
            found.append((rel, None, shard))
            continue
        found.append((rel, path, shard))
    return found


def _extract_shards(
    shards: list[tuple[str, Path | None, dict | None]],
    normalized: Path,
    result: ReleaseCheck,
) -> dict[str, Path]:
    """Extract shard members into ``normalized``. Return member path -> file."""
    extracted: dict[str, Path] = {}
    owners: dict[str, str] = {}
    for label, path, shard in shards:
        if path is None or shard is None:
            continue
        file_count = _expect_int(shard.get("file_count"), f"{label} file_count", result)
        try:
            archive = tarfile.open(path, "r:xz")
        except (tarfile.TarError, OSError, EOFError, lzma.LZMAError) as exc:
            result.errors.append(f"{label} is not a readable tar.xz archive: {exc}")
            continue
        regular = 0
        with archive:
            for member in archive:
                if member.isdir():
                    continue
                regular += 1
                name = _safe_member(member.name)
                if name is None or not member.isreg():
                    result.errors.append(f"{label} has an unsafe member {member.name!r}")
                    continue
                previous = owners.get(name)
                if previous is not None:
                    result.errors.append(f"duplicate member {name} in {label} and {previous}")
                    continue
                owners[name] = label
                target = normalized / name
                if normalized.resolve() not in target.resolve().parents:
                    result.errors.append(f"{label} member {name} escapes the extract directory")
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                if source is None:
                    result.errors.append(f"{label} member {name} has no content")
                    continue
                with source, target.open("wb") as handle:
                    shutil.copyfileobj(source, handle)
                extracted[name] = target
        if file_count is not None and regular != file_count:
            result.errors.append(f"{label} has {regular} files, RELEASE.json file_count is {file_count}")
    return extracted


def _check_totals(release: dict, extracted: dict[str, Path], result: ReleaseCheck) -> None:
    totals = release.get("totals")
    if not isinstance(totals, dict):
        result.errors.append("RELEASE.json totals is missing")
        return
    act_files = [rel for rel in extracted if rel.startswith("acts/")]
    relation_files = [rel for rel in extracted if rel.startswith("relations/")]
    other = [rel for rel in extracted if not rel.startswith(("acts/", "relations/"))]
    for rel in sorted(other):
        result.errors.append(f"extracted file {rel} is outside acts/ and relations/")
    _expect_count(totals, "act_files", len(act_files), result)
    _expect_count(totals, "relation_files", len(relation_files), result)
    _expect_count(totals, "shard_files", len(extracted), result)
    shards = release.get("shards")
    if isinstance(shards, list) and "shard_bytes" in totals:
        sizes = [shard.get("bytes") for shard in shards if isinstance(shard, dict)]
        if len(sizes) == len(shards) and all(isinstance(size, int) and not isinstance(size, bool) for size in sizes):
            expected = _expect_int(totals.get("shard_bytes"), "totals.shard_bytes", result)
            actual = sum(sizes)
            if expected is not None and expected != actual:
                result.errors.append(f"totals.shard_bytes is {expected}, shard bytes sum to {actual}")


def _expect_count(totals: dict, key: str, actual: int, result: ReleaseCheck) -> None:
    expected = _expect_int(totals.get(key), f"totals.{key}", result)
    if expected is not None and expected != actual:
        result.errors.append(f"totals.{key} is {expected}, extracted {actual}")


def _check_normalized_manifest(
    root: Path,
    release: dict,
    normalized: Path,
    extracted: dict[str, Path],
    result: ReleaseCheck,
) -> bool:
    meta = release.get("normalized_manifest")
    if not isinstance(meta, dict):
        result.errors.append("RELEASE.json normalized_manifest is missing")
        return False
    rel = meta.get("path")
    if not isinstance(rel, str) or _safe_rel(rel) is None:
        result.errors.append("normalized_manifest.path is missing or unsafe")
        return False
    path = root / rel
    if not path.is_file():
        result.errors.append(f"{rel} is missing")
        return False
    try:
        raw = lzma.decompress(path.read_bytes())
    except (lzma.LZMAError, OSError) as exc:
        result.errors.append(f"{rel} did not decompress: {exc}")
        return False
    expected_hash = meta.get("sha256_uncompressed")
    actual_hash = sha256_bytes(raw)
    if not isinstance(expected_hash, str) or not _SHA256.fullmatch(expected_hash):
        result.errors.append("normalized_manifest.sha256_uncompressed is missing or not 64 hex chars")
    elif actual_hash != expected_hash.lower():
        result.errors.append(
            f"decompressed {rel} sha256 {actual_hash} != "
            f"normalized_manifest.sha256_uncompressed {expected_hash.lower()}"
        )
    rows: dict[str, dict] = {}
    ok = True
    for number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            result.errors.append(f"{rel}:{number} is not JSON: {exc}")
            ok = False
            continue
        if not isinstance(row, dict):
            result.errors.append(f"{rel}:{number} is not an object")
            ok = False
            continue
        relpath = row.get("relpath")
        if not isinstance(relpath, str) or _safe_rel(relpath) is None:
            result.errors.append(f"{rel}:{number} has an unsafe relpath")
            ok = False
            continue
        if relpath in rows:
            result.errors.append(f"{rel} lists {relpath} more than once")
            ok = False
            continue
        rows[relpath] = row
        if not _match_manifest_row(rel, number, row, normalized, result):
            ok = False
    if isinstance(meta.get("rows"), int) and not isinstance(meta.get("rows"), bool) and meta["rows"] != len(rows):
        result.errors.append(f"normalized_manifest.rows is {meta['rows']}, decompressed manifest has {len(rows)}")
        ok = False
    for relpath in sorted(set(extracted) - set(rows)):
        result.errors.append(f"extracted file {relpath} has no manifest row")
        ok = False
    for relpath in sorted(set(rows) - set(extracted)):
        result.errors.append(f"manifest row {relpath} has no extracted file")
        ok = False
    return ok


def _match_manifest_row(manifest: str, number: int, row: dict, normalized: Path, result: ReleaseCheck) -> bool:
    relpath = str(row["relpath"])
    path = normalized / relpath
    label = f"{manifest}:{number} {relpath}"
    if not path.is_file():
        result.errors.append(f"{label} was not extracted")
        return False
    expected_size = row.get("bytes")
    expected_hash = row.get("sha256")
    if isinstance(expected_size, bool) or not isinstance(expected_size, int):
        result.errors.append(f"{label} bytes is missing")
        return False
    if not isinstance(expected_hash, str) or not _SHA256.fullmatch(expected_hash):
        result.errors.append(f"{label} sha256 is missing")
        return False
    try:
        data = decompress_bytes(path.read_bytes())
    except (OSError, ZstdError) as exc:
        result.errors.append(f"{label} did not decompress: {exc}")
        return False
    actual_hash = sha256_bytes(data)
    if len(data) != expected_size or actual_hash != expected_hash.lower():
        result.errors.append(
            f"{label} decompressed content is {len(data)} bytes sha256 {actual_hash}, "
            f"manifest says {expected_size} bytes sha256 {expected_hash.lower()}"
        )
        return False
    return True


def _check_compressed_sidecars(root: Path, release: dict, result: ReleaseCheck) -> None:
    discovery = release.get("discovery_manifest")
    if isinstance(discovery, dict):
        _check_xz_record(
            root,
            discovery,
            "discovery_manifest",
            result,
            inner_field="sha256",
            inner_key="discovery_id",
        )
    elif discovery is not None:
        result.errors.append("discovery_manifest is not an object")
    reports = release.get("reports")
    if reports is None:
        return
    if not isinstance(reports, list):
        result.errors.append("RELEASE.json reports is not a list")
        return
    for index, report in enumerate(reports):
        if not isinstance(report, dict):
            result.errors.append(f"reports[{index}] is not an object")
            continue
        path = report.get("path")
        if isinstance(path, str) and path.endswith(".xz"):
            if "decompressed_sha256" not in report:
                result.errors.append(f"{path} is xz-compressed but has no decompressed_sha256")
                continue
            _check_xz_record(root, report, path, result)


def _check_xz_record(
    root: Path,
    record: dict,
    label: str,
    result: ReleaseCheck,
    *,
    inner_field: str | None = None,
    inner_key: str | None = None,
) -> None:
    rel = record.get("path")
    if not isinstance(rel, str) or _safe_rel(rel) is None:
        result.errors.append(f"{label} path is missing or unsafe")
        return
    path = root / rel
    if not path.is_file():
        result.errors.append(f"{rel} is missing")
        return
    try:
        raw = lzma.decompress(path.read_bytes())
    except (lzma.LZMAError, OSError) as exc:
        result.errors.append(f"{rel} did not decompress: {exc}")
        return
    expected = record.get("decompressed_sha256")
    actual = sha256_bytes(raw)
    if not isinstance(expected, str) or not _SHA256.fullmatch(expected):
        result.errors.append(f"{rel} decompressed_sha256 is missing or not 64 hex chars")
    elif actual != expected.lower():
        result.errors.append(f"decompressed {rel} sha256 {actual} != {expected.lower()}")
    if inner_key is None or inner_field is None or inner_key not in record:
        return
    wanted = record.get(inner_key)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        result.errors.append(f"{rel} is not JSON: {exc}")
        return
    if not isinstance(payload, dict):
        result.errors.append(f"{rel} JSON is not an object")
        return
    found = payload.get(inner_field)
    if found != wanted:
        result.errors.append(f"{rel} {inner_field} is {found!r}, RELEASE.json {inner_key} is {wanted!r}")


def _check_contracts(release: dict, data_dir: Path, result: ReleaseCheck) -> None:
    totals = release.get("totals")
    expected = totals.get("act_files") if isinstance(totals, dict) else None
    if isinstance(expected, bool) or not isinstance(expected, int):
        result.errors.append("totals.act_files is missing, so the contract check has no expected act count")
        expected = None
    try:
        outcome = evaluate_stored_acts(data_dir / "normalized")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        result.errors.append(f"contract check failed to run: {exc}")
        return
    result.acts = int(outcome.get("acts") or 0)
    if expected is not None and result.acts != expected:
        result.errors.append(f"contract check saw {result.acts} acts, RELEASE.json totals.act_files is {expected}")
    if not outcome.get("passes"):
        failed = outcome.get("failed")
        dupes = outcome.get("duplicate_canonical_ids")
        result.errors.append(f"contract check did not pass ({failed} failed, {dupes} duplicate canonical ids)")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _safe_rel(value: str) -> str | None:
    if not value or value.startswith(("/", "\\")):
        return None
    if re.match(r"^[A-Za-z]:", value):
        return None
    pure = PurePosixPath(value)
    if pure.is_absolute():
        return None
    parts = pure.parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        return None
    return "/".join(parts)


def _safe_member(name: str) -> str | None:
    cleaned = name[2:] if name.startswith("./") else name
    return _safe_rel(cleaned)


def _expect_int(value: object, label: str, result: ReleaseCheck) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        result.errors.append(f"{label} is missing or not an integer")
        return None
    return value
