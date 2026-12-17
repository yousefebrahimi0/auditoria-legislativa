"""Score the parser on the blind held-out set.

The set is benchmark/heldout/blind.jsonl. Labels were read off the act text.
This script does not change the parser. --check fails when precision, recall,
structure or status falls below the recorded baseline. The baseline is the
score of the current parser, misses included.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.parse.release_io import iter_members
from legiaudit.parse.resolve import apply_pending_repeal, future_changes
from legiaudit.parse.run import _view
from legiaudit.paths import repo_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score the blind held-out citation set")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument(
        "--release",
        type=Path,
        default=repo_root() / "corpus" / "releases" / "2026-12-17",
    )
    args = parser.parse_args(argv)
    rows = [
        json.loads(line)
        for line in (repo_root() / "benchmark" / "heldout" / "blind.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = score_blind(rows, args.release)
    drops: list[str] = []
    if args.baseline is not None:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        for key in ("precision", "recall", "structure", "status"):
            if report[key] + 1e-9 < float(baseline[key]):
                drops.append(f"{key} {report[key]} < baseline {baseline[key]}")
        report["baseline"] = {key: baseline[key] for key in ("precision", "recall", "structure", "status")}
        report["baseline_drops"] = drops
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.check and drops:
        return 1
    return 0


def score_blind(rows: list[dict], release: Path) -> dict:
    wanted = {row["act_id"] for row in rows}
    lights = []
    full: dict[str, object] = {}
    kept_relations: list[dict] = []
    for _name, payload in iter_members(release, "acts/"):
        act = json.loads(payload)
        canonical = str(act.get("canonical_id") or "")
        lights.append(_view(act, keep_text=False))
        if canonical in wanted:
            full[canonical] = _view(act, keep_text=True)
    missing = wanted - set(full)
    if missing:
        raise RuntimeError(f"blind set acts missing from the release: {sorted(missing)}")
    for _name, payload in iter_members(release, "relations/"):
        for line in payload.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("type") in {"repeals", "suspends"}:
                kept_relations.append(row)
    index = CorpusIndex.from_acts(lights)
    release_json = json.loads((release / "RELEASE.json").read_text(encoding="utf-8"))
    as_of = date.fromisoformat(str(release_json["release_date"])[:10])
    rules = future_changes(kept_relations, as_of)
    scorer = _scorer()
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for act_id, view in full.items():
        for ref in extract_references(view, index):
            article = _article(view, ref.source_eId)
            apply_pending_repeal(
                ref,
                rules,
                citing_article=None if article is None else article.number,
                citing_suffix=None if article is None else article.suffix,
            )
            article_eid, number = scorer._unit_of(view, ref.source_eId)
            grouped[(act_id, article_eid, number)].append(
                {
                    "start": ref.start,
                    "end": ref.end,
                    "status": ref.status.value if ref.status else None,
                    "structure": ref.structure.model_dump(mode="json") if ref.structure else None,
                }
            )
    report = scorer.score_predictions(rows, grouped)
    report["set"] = "benchmark/heldout/blind.jsonl"
    report["release"] = release.name
    return report


def _article(view, source_eid: str):
    for article in view.articles:
        if article.eId == source_eid or any(number.eId == source_eid for number in article.numbers):
            return article
    return None


def _scorer():
    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations_blind", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    sys.exit(main())
