"""Verifier checks on tiny synthetic releases. The real corpus is not unpacked here."""

from __future__ import annotations

import hashlib
import io
import json
import lzma
import tarfile
from datetime import UTC, date, datetime
from pathlib import Path

from legiaudit.cli import main
from legiaudit.contracts.check import check_act
from legiaudit.normalize.dre_tree import build_act
from legiaudit.release import MAX_RELEASE_FILE_BYTES, verify_release
from legiaudit.storage.compress import compress_bytes, sha256_bytes

CANONICAL_ID = "eli/lei/1/2020/p"
ACT_MEMBER = "acts/eli_lei_1_2020_p.json.zst"
RELATION_MEMBER = "relations/eli_lei_1_2020_p.jsonl.zst"


def test_size_limit_is_45_mib() -> None:
    assert MAX_RELEASE_FILE_BYTES == 45 * 1024 * 1024


def test_good_release_passes(tmp_path: Path) -> None:
    root = _release(tmp_path / "good")
    check = verify_release(root)
    assert check.errors == [], check.errors
    assert check.acts == 1
    assert check.files == 2
    assert main(["verify-release", str(root)]) == 0


def test_tampered_shard_hash_fails(tmp_path: Path) -> None:
    root = _release(tmp_path / "hash", tamper_shard_hash=True)
    check = verify_release(root)
    assert check.errors
    assert any("sha256" in error and "shards/acts.tar.xz" in error for error in check.errors)
    assert main(["verify-release", str(root)]) == 1


def test_missing_manifest_row_fails(tmp_path: Path) -> None:
    root = _release(tmp_path / "manifest", drop_manifest_row=True)
    check = verify_release(root)
    assert any("no manifest row" in error for error in check.errors), check.errors
    assert main(["verify-release", str(root)]) == 1


def test_duplicate_member_fails(tmp_path: Path) -> None:
    root = _release(tmp_path / "duplicate", duplicate_member=True)
    check = verify_release(root)
    assert any("duplicate member" in error for error in check.errors), check.errors
    assert main(["verify-release", str(root)]) == 1


def test_oversized_file_fails(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("legiaudit.release.MAX_RELEASE_FILE_BYTES", 32)
    root = _release(tmp_path / "oversize", oversized=b"x" * 64)
    check = verify_release(root)
    assert any("exceeds" in error and "extra/big.bin" in error for error in check.errors), check.errors
    assert main(["verify-release", str(root)]) == 1


def _release(
    root: Path,
    *,
    tamper_shard_hash: bool = False,
    drop_manifest_row: bool = False,
    duplicate_member: bool = False,
    oversized: bytes | None = None,
) -> Path:
    act_raw = _act_bytes()
    relation_raw = b""
    act_zst = compress_bytes(act_raw)
    relation_zst = compress_bytes(relation_raw)
    members = {
        "shards/acts.tar.xz": {ACT_MEMBER: act_zst},
        "shards/relations.tar.xz": {RELATION_MEMBER: relation_zst},
    }
    if duplicate_member:
        members["shards/relations.tar.xz"][ACT_MEMBER] = act_zst
    for rel, files in members.items():
        _tar_xz(root / rel, files)

    rows = [
        _manifest_row(ACT_MEMBER, act_raw, "normalized"),
        _manifest_row(RELATION_MEMBER, relation_raw, "relations"),
    ]
    if drop_manifest_row:
        rows = rows[:1]
    manifest_raw = b"".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n" for row in rows
    )
    _xz(root / "reports/normalized-manifest.jsonl.xz", manifest_raw)

    discovery_id = "ab" * 32
    discovery_raw = (
        json.dumps({"acts": [], "sha256": discovery_id, "sitemaps": [], "total": 0}, indent=2, sort_keys=True) + "\n"
    ).encode()
    _xz(root / "discovery/manifest.json.xz", discovery_raw)
    note_raw = b'{"ok":true}\n'
    _xz(root / "reports/note.json.xz", note_raw)
    (root / "README.md").write_text("synthetic release\n", encoding="utf-8")
    if oversized is not None:
        extra = root / "extra/big.bin"
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_bytes(oversized)

    shards = []
    for rel in ("shards/acts.tar.xz", "shards/relations.tar.xz"):
        path = root / rel
        data = path.read_bytes()
        file_count = 2 if duplicate_member and rel.endswith("relations.tar.xz") else 1
        shards.append(
            {
                "path": rel,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "file_count": file_count,
                "contents": rel,
            }
        )
    if tamper_shard_hash:
        shards[0]["sha256"] = "0" * 64
    release = {
        "shards": shards,
        "totals": {
            "act_files": 1,
            "relation_files": 1,
            "shard_files": 2,
            "shard_bytes": sum(item["bytes"] for item in shards),
        },
        "normalized_manifest": {
            "path": "reports/normalized-manifest.jsonl.xz",
            "sha256_uncompressed": sha256_bytes(manifest_raw),
            "rows": len(rows),
        },
        "discovery_manifest": {
            "path": "discovery/manifest.json.xz",
            "decompressed_sha256": sha256_bytes(discovery_raw),
            "discovery_id": discovery_id,
        },
        "reports": [
            {
                "path": "reports/normalized-manifest.jsonl.xz",
                "decompressed_sha256": sha256_bytes(manifest_raw),
            },
            {
                "path": "reports/note.json.xz",
                "decompressed_sha256": sha256_bytes(note_raw),
            },
            {
                "path": "README.md",
                "bytes": (root / "README.md").stat().st_size,
                "sha256": sha256_bytes((root / "README.md").read_bytes()),
            },
        ],
    }
    (root / "RELEASE.json").write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8")
    _write_sums(root)
    return root


def _manifest_row(relpath: str, raw: bytes, role: str) -> dict[str, object]:
    return {
        "bytes": len(raw),
        "canonical_id": CANONICAL_ID,
        "relpath": relpath,
        "role": role,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _act_bytes() -> bytes:
    items = [_fragment("1", "0", "Artigo 1.º", "Texto unico do artigo.", index=0)]
    bundle = {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {"ConteudoTitle": "Lei n.º 1/2020", "ELI": None},
                "DiplomaLegis": {"Id": "9", "Numero": "1/2020", "DataPublicacao": "2020-01-02"},
                "Serie": {"Nome": "I"},
            }
        },
        "tree": {"LegConsBase": {"List": items}, "DataUltimaConsolidada": "2024-01-01"},
        "key": "2020-1",
        "year": 2020,
        "frag_id": "1",
        "tipo": "lei",
        "page_url": "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2020-1",
        "version_token": "tok",
        "fetched_at": datetime(2026, 12, 16, tzinfo=UTC).isoformat(),
    }
    act = build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id=CANONICAL_ID,
        eli=CANONICAL_ID,
        eli_url=None,
        eli_type="lei",
        region="p",
        sitemap_lastmod=date(2026, 12, 1),
    )
    result = check_act(act, [])
    assert result.failures == [], [(item.error_class, item.message) for item in result.failures]
    return json.dumps(act.model_dump(mode="json"), ensure_ascii=False).encode()


def _fragment(fragment_id: str, parent: str, name: str, text: str, *, index: int) -> dict:
    return {
        "ConsolidacaoFragmento": {
            "Id": fragment_id,
            "PaiId": parent,
            "Name": name,
            "IndexOrdem": index,
            "IsAnexo": False,
        },
        "FragmentoVersao": {
            "Texto": text,
            "Epigrafe": "",
            "VersaoEstadoId": "6",
            "DataEntradaVigor": "1900-01-01T00:00:00",
            "Tituo": name,
        },
        "AlteracoesList": {"List": []},
        "Nota": {"List": []},
    }


def _tar_xz(path: Path, members: dict[str, bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:xz") as archive:
        for name in sorted(members):
            data = members[name]
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))


def _xz(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(lzma.compress(data))


def _write_sums(root: Path) -> None:
    lines = []
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        rel = path.relative_to(root).as_posix()
        if rel == "SHA256SUMS":
            continue
        lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel}")
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
