"""Command line: collect, extract citations, fetch-raw, validate, export-schemas, verify-release."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from legiaudit.citations.apply import apply_stored_references
from legiaudit.collect.full import collect_full, crawl_status
from legiaudit.collect.gate import collect_contract_gate, evaluate_committed
from legiaudit.collect.prototype import CORPUS_TAG, collect_prototype, load_prototype_spec
from legiaudit.collect.renormalize import renormalize
from legiaudit.collect.sample import collect_citation_sample
from legiaudit.contracts.check import evaluate_stored_acts
from legiaudit.detect.lean_emit import proof_keys, render_shard, scan_bodies, select_bodies
from legiaudit.detect.run import detect_with_index
from legiaudit.lean_gen import write_lean_shard
from legiaudit.model.schema_export import SCHEMAS, export_schemas, load_schema
from legiaudit.model.types import Act, Relation
from legiaudit.parse.run import parse_corpus
from legiaudit.paths import data_dir
from legiaudit.release import verify_release
from legiaudit.sources.guard import COMPARE_ONLY_HOSTS
from legiaudit.storage.client import meta_key_for, open_storage
from legiaudit.storage.compress import decompress_bytes, decompress_json, sha256_bytes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="legiaudit")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("collect-prototype", help="Fetch the 3 prototype acts and write the corpus")
    sub.add_parser(
        "collect-citation-sample",
        help="Fetch the named citation-sample acts (local storage)",
    )
    sub.add_parser(
        "collect-contract-gate",
        help="Select, fetch and normalise the 30 to 50 act contract-gate sample",
    )
    contracts = sub.add_parser(
        "check-contracts",
        help="Re-check the committed contract-gate corpus, or a crawl data dir",
    )
    contracts.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Re-check <data-dir>/normalized instead of the committed sample. No network.",
    )
    fetch = sub.add_parser("fetch-raw", help="Restore a raw snapshot by sha256 or corpus tag")
    fetch.add_argument("target")
    sub.add_parser("extract-citations", help="Fill reference lists from the normalised articles")
    sub.add_parser("validate", help="Check committed corpus files against the JSON Schemas")
    sub.add_parser("export-schemas", help="Rewrite schemas/ from the Pydantic models")
    full = sub.add_parser(
        "collect-full",
        help="Resumable crawl of every current consolidated act (writes outside data/)",
    )
    full.add_argument("--corpus-tag", default="full-corpus")
    full.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Root for raw, intermediate, checkpoints, progress and logs (default <repo>/.local/full)",
    )
    full.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    full.add_argument("--limit", type=int, default=None, help="Process at most N acts that still need work")
    full.add_argument(
        "--retry-failed",
        action="store_true",
        help="Fetch acts marked failed again. Done acts stay skipped when --resume is on",
    )
    full.add_argument(
        "--output-normalized-dir",
        type=Path,
        default=None,
        help="Where normalised JSON is written (default <data-dir>/normalized)",
    )
    status = sub.add_parser(
        "crawl-status",
        help="Rewrite and print the full-corpus coverage report without fetching",
    )
    status.add_argument("--data-dir", type=Path, default=None)
    status.add_argument(
        "--retry-failed",
        action="store_true",
        help="Count failed acts as remaining work when estimating ETA",
    )
    renorm = sub.add_parser(
        "renormalize",
        help="Rebuild normalized/ from stored raw responses. Does not contact DRE.",
    )
    renorm.add_argument("--data-dir", type=Path, required=True)
    renorm.add_argument("--corpus-tag", default=None)
    renorm.add_argument(
        "--output-normalized-dir",
        type=Path,
        default=None,
        help="Where normalised JSON is written (default <data-dir>/normalized)",
    )
    parsed = sub.add_parser(
        "parse-corpus",
        help="Parse article trees and citations from a frozen corpus release (no network)",
    )
    parsed.add_argument("release_dir", type=Path, help="Directory with RELEASE.json, SHA256SUMS and shards/")
    parsed.add_argument(
        "--data-dir",
        type=Path,
        required=True,
        help="Where trees, citations and resolutions are written. Use .local/ or a path outside the repo",
    )
    parsed.add_argument("--subset", choices=("all", "ci"), default="all")
    parsed.add_argument("--limit", type=int, default=None, help="Keep the first N selected acts, sorted by id")
    parsed.add_argument("--as-of", default=None, help="ISO date for pending_repeal. Default: RELEASE.json release_date")
    parsed.add_argument(
        "--summary",
        type=Path,
        default=None,
        help="Also write the compact summary JSON here (.xz when the path ends in .xz)",
    )
    parsed.add_argument(
        "--with-benchmark",
        action="store_true",
        help="Include frozen-benchmark scores in the summary",
    )
    detect = sub.add_parser(
        "detect",
        help="Write candidate findings for broken references and numbering (no network)",
    )
    detect.add_argument("release_dir", type=Path)
    detect.add_argument("--data-dir", type=Path, required=True, help="Full findings go here, outside git")
    detect.add_argument("--subset", choices=("all", "ci"), default="all")
    detect.add_argument(
        "--reports-dir",
        type=Path,
        default=None,
        help="Compact report (counts, examples, manifest). Omit to skip",
    )
    detect.add_argument(
        "--emit-lean",
        action="store_true",
        help="Regenerate the small numbering Lean shard from this release and mark those faults proved",
    )
    verify = sub.add_parser(
        "verify-release",
        help="Check a frozen corpus release directory against its RELEASE.json",
    )
    verify.add_argument(
        "release_dir",
        type=Path,
        help="Directory that contains RELEASE.json, SHA256SUMS and shards/",
    )
    args = parser.parse_args(argv)
    if args.command == "collect-prototype":
        return _collect()
    if args.command == "collect-citation-sample":
        storage = open_storage()
        report = collect_citation_sample(storage)
        print(json.dumps({"storage": storage.backend, "report": report}, indent=2, default=str))
        return 0
    if args.command == "collect-contract-gate":
        storage = open_storage()
        report = collect_contract_gate(storage)
        keys = ("passes", "acts_selected", "acts_failed", "fail_fraction", "requests_made", "hard_stop")
        brief = {key: report[key] for key in keys}
        print(json.dumps({"storage": storage.backend, **brief}, indent=2))
        return 0 if report["passes"] else 1
    if args.command == "check-contracts":
        if args.data_dir is not None:
            outcome = evaluate_stored_acts(args.data_dir / "normalized")
            print(json.dumps(outcome, indent=2))
            return 0 if outcome["passes"] else 1
        outcome = evaluate_committed()
        print(
            json.dumps(
                {key: outcome[key] for key in ("acts", "failed", "fail_fraction", "hard_stop", "passes")},
                indent=2,
            )
        )
        return 0 if outcome["passes"] else 1
    if args.command == "extract-citations":
        counts = apply_stored_references()
        print(json.dumps({"acts": len(counts), "references": sum(counts.values())}))
        return 0
    if args.command == "fetch-raw":
        return _fetch_raw(args.target)
    if args.command == "validate":
        return _validate()
    if args.command == "export-schemas":
        export_schemas()
        print("wrote schemas/")
        return 0
    if args.command == "collect-full":
        return _collect_full(args)
    if args.command == "crawl-status":
        return _crawl_status(args)
    if args.command == "renormalize":
        return _renormalize(args)
    if args.command == "parse-corpus":
        return _parse_corpus(args)
    if args.command == "detect":
        return _detect(args)
    if args.command == "verify-release":
        return _verify_release(args.release_dir)
    parser.error(args.command)
    return 2


def _collect_full(args: argparse.Namespace) -> int:
    try:
        report = collect_full(
            corpus_tag=args.corpus_tag,
            data_dir=args.data_dir,
            resume=args.resume,
            limit=args.limit,
            retry_failed=args.retry_failed,
            output_normalized_dir=args.output_normalized_dir,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(_crawl_brief(report), indent=2))
    return 1 if report.get("hard_stop") else 0


def _renormalize(args: argparse.Namespace) -> int:
    try:
        report = renormalize(
            args.data_dir,
            corpus_tag=args.corpus_tag,
            normalized_dir=args.output_normalized_dir,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    if report["failed"] or report["duplicate_canonical_ids"]:
        return 1
    return 0


def _parse_corpus(args: argparse.Namespace) -> int:
    as_of = None
    if args.as_of:
        from datetime import date

        try:
            as_of = date.fromisoformat(args.as_of)
        except ValueError:
            print(f"Invalid --as-of {args.as_of}", file=sys.stderr)
            return 2
    try:
        result = parse_corpus(
            args.release_dir,
            args.data_dir,
            subset=args.subset,
            limit=args.limit,
            as_of=as_of,
            summary_path=args.summary,
            with_benchmark=args.with_benchmark,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if result.errors and not result.summary:
        for error in result.errors:
            print(error, file=sys.stderr)
        return 2
    brief = {
        key: result.summary.get(key)
        for key in (
            "release_id",
            "acts",
            "citations",
            "resolution_rate",
            "by_status",
            "relations",
            "relation_resolution_rate",
            "error_count",
        )
    }
    print(json.dumps(brief, indent=2, ensure_ascii=False))
    return 1 if result.errors else 0


def _committed_numbering_proofs() -> set[str]:
    """Faults the committed Lean shard already proves. Used when --emit-lean is off."""
    path = Path(__file__).resolve().parents[2] / "lean" / "numbering-bodies.json"
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return proof_keys(data.get("bodies") or [])


def _detect(args: argparse.Namespace) -> int:
    proved: set[str] = set() if args.emit_lean else _committed_numbering_proofs()
    release_sha = None
    if args.emit_lean:
        from legiaudit.release import verify_release as _verify

        check = _verify(args.release_dir)
        if check.errors:
            for error in check.errors:
                print(error, file=sys.stderr)
            return 1
        sums = (args.release_dir / "SHA256SUMS").read_bytes()
        release_sha = sha256_bytes(sums)
        chosen = select_bodies(scan_bodies(args.release_dir))
        shard = repo_lean_numbering()
        shard.write_text(render_shard(chosen, release_sha), encoding="utf-8")
        release_hash = shard.parent.parent / "ReleaseHash.lean"
        release_hash.write_text(
            "namespace AuditoriaLegislativa.ReleaseHash\n\n"
            "/-- sha256 of corpus/releases/2026-12-17/SHA256SUMS. -/\n"
            f"def frozenReleaseSha256 : String := \"{release_sha}\"\n\n"
            "end AuditoriaLegislativa.ReleaseHash\n",
            encoding="utf-8",
        )
        (args.data_dir).mkdir(parents=True, exist_ok=True)
        (args.data_dir / "lean-bodies.json").write_text(
            json.dumps(chosen, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        proved = proof_keys(chosen)
        print(json.dumps({"lean_bodies": len(chosen), "lean_faults": len(proved), "release_sha256": release_sha}))
    try:
        summary = detect_with_index(args.release_dir, args.data_dir, subset=args.subset, proved=proved)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    public = {key: value for key, value in summary.items() if key != "lean_bodies"}
    if args.reports_dir is not None:
        args.reports_dir.mkdir(parents=True, exist_ok=True)
        (args.reports_dir / "summary.json").write_text(
            json.dumps(public, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        manifest = {
            "disclaimer": public["disclaimer"],
            "release_id": public["release_id"],
            "release_sha256": public["release_sha256"],
            "subset": public["subset"],
            "findings_sha256": public["findings_sha256"],
            "findings": public["findings"],
            "lean_proven": public["lean_proven"],
        }
        (args.reports_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    brief = {
        key: public.get(key)
        for key in (
            "release_id",
            "subset",
            "acts",
            "findings",
            "by_detector",
            "by_status",
            "lean_proven",
            "error_count",
        )
    }
    print(json.dumps(brief, indent=2, ensure_ascii=False))
    return 1 if public["error_count"] else 0


def repo_lean_numbering() -> Path:
    return Path(__file__).resolve().parents[2] / "lean" / "AuditoriaLegislativa" / "Acts" / "Numbering.lean"


def _verify_release(release_dir: Path) -> int:
    check = verify_release(release_dir)
    if check.errors:
        for error in check.errors:
            print(error, file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, "release": str(release_dir), "acts": check.acts, "files": check.files}))
    return 0


def _crawl_status(args: argparse.Namespace) -> int:
    try:
        report = crawl_status(args.data_dir, retry_failed=args.retry_failed)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(_crawl_brief(report), indent=2))
    return 0


def _crawl_brief(report: dict) -> dict:
    keys = (
        "corpus_tag",
        "data_dir",
        "discovered",
        "done",
        "failed",
        "pending",
        "contract_failed",
        "requests_made",
        "elapsed_seconds",
        "eta_seconds",
        "hard_stop",
        "interrupted",
        "discovery_sha256",
        "coverage_json",
        "coverage_markdown",
        "normalized_manifest",
        "duplicate_canonical_ids",
        "canonical_collisions",
    )
    return {key: report.get(key) for key in keys}


def _collect() -> int:
    storage = open_storage()
    report = collect_prototype(storage)
    spec = load_prototype_spec()
    shard_name = spec["lean_shard"]
    chosen = next(item for item in report["acts"] if item["name"] == shard_name)
    lean = write_lean_shard(shard_name, chosen["canonical_id"])
    print(json.dumps({"storage": storage.backend, "report": report, "lean": lean}, indent=2, default=str))
    return 0


def _fetch_raw(target: str) -> int:
    storage = open_storage()
    manifest = (data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl").read_bytes().splitlines()
    wanted = []
    for line in manifest:
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("storage_key") and (row.get("sha256") == target or row.get("corpus_tag") == target):
            wanted.append(row)
    if target != CORPUS_TAG:
        wanted = [row for row in wanted if row.get("sha256") == target]
    if not wanted:
        print(f"No raw manifest row for {target}", file=sys.stderr)
        return 1
    for row in wanted:
        key = row["storage_key"]
        data = storage.get_bytes(key)
        digest = sha256_bytes(data)
        if digest != row["sha256"]:
            print(f"Hash mismatch for {key}: {digest} != {row['sha256']}", file=sys.stderr)
            return 1
        meta = storage.get_bytes(meta_key_for(key))
        print(json.dumps({"storage_key": key, "sha256": digest, "bytes": len(data), "meta": json.loads(meta)}))
    return 0


def _validate() -> int:
    errors = validate_repo()
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("corpus ok")
    return 0


def validate_repo() -> list[str]:
    errors: list[str] = []
    for name in SCHEMAS:
        on_disk = load_schema(name)
        fresh = SCHEMAS[name].model_json_schema()
        if on_disk != fresh:
            errors.append(f"schemas/{name} does not match the Pydantic model")
    validators = {name: Draft202012Validator(load_schema(name)) for name in SCHEMAS}
    acts_dir = data_dir() / "normalized" / "acts"
    if not acts_dir.is_dir():
        errors.append("missing data/normalized/acts")
        return errors
    for path in sorted(acts_dir.glob("*.json.zst")):
        payload = decompress_json(path.read_bytes())
        errors.extend(_check(validators["act.schema.json"], payload, str(path)))
        Act.model_validate(payload)
    relations_dir = data_dir() / "relations"
    if not (relations_dir / "relations.jsonl.zst").is_file():
        errors.append("missing data/relations/relations.jsonl.zst")
    if relations_dir.is_dir():
        for relations_path in sorted(relations_dir.glob("*.jsonl.zst")):
            raw = decompress_bytes(relations_path.read_bytes())
            for index, line in enumerate(raw.splitlines(), start=1):
                if not line.strip():
                    continue
                payload = json.loads(line)
                label = f"{relations_path}:{index}"
                errors.extend(_check(validators["relation.schema.json"], payload, label))
                Relation.model_validate(payload)
    manifest_dir = data_dir() / "manifests"
    if not (manifest_dir / f"{CORPUS_TAG}.jsonl").is_file():
        errors.append(f"missing {manifest_dir / f'{CORPUS_TAG}.jsonl'}")
    if manifest_dir.is_dir():
        for manifest_path in sorted(manifest_dir.glob("*.jsonl")):
            for index, line in enumerate(manifest_path.read_bytes().splitlines(), start=1):
                if not line.strip():
                    continue
                payload = json.loads(line)
                errors.extend(
                    _check(validators["manifest-row.schema.json"], payload, f"{manifest_path}:{index}")
                )
    errors.extend(_compare_only_scan())
    return errors


def _check(validator: Draft202012Validator, payload: object, label: str) -> list[str]:
    found = []
    for error in validator.iter_errors(payload):
        found.append(f"{label}: {error.json_path}: {error.message}")
    return found


def _compare_only_scan() -> list[str]:
    errors = []
    root = data_dir()
    if not root.is_dir():
        return errors
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix == ".zst":
            try:
                text = decompress_bytes(path.read_bytes()).decode("utf-8", errors="replace")
            except Exception:
                text = ""
        else:
            text = path.read_text(encoding="utf-8", errors="replace")
        lowered = text.lower()
        for host in COMPARE_ONLY_HOSTS:
            if host in lowered:
                errors.append(f"{path} contains compare-only host {host}")
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
