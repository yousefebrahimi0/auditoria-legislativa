"""Score a Phase 4a citation file.

``benchmark/heldout/dev.jsonl`` was used while the rules were written.
``benchmark/heldout/phase4a-blind.jsonl`` was drawn after the code was frozen.
--check fails when a score falls below the recorded baseline.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.parse.release_io import iter_members
from legiaudit.parse.run import _view
from legiaudit.paths import repo_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score the Phase 4a held-out set")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument(
        "--cases",
        type=Path,
        default=repo_root() / "benchmark" / "heldout" / "phase4a-blind.jsonl",
    )
    parser.add_argument("--release", type=Path, default=repo_root() / "corpus" / "releases" / "2026-12-17")
    parser.add_argument(
        "--before-parser",
        type=Path,
        default=None,
        help="Phase 3 extract.py to score as the before column",
    )
    args = parser.parse_args(argv)
    rows = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = score_cases(rows, args.release, args.before_parser)
    report["set"] = str(args.cases)
    drops: list[str] = []
    if args.baseline is not None:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        for key in ("precision", "recall", "structure", "status"):
            if report[key] + 1e-9 < float(baseline[key]):
                drops.append(f"{key} {report[key]} < baseline {baseline[key]}")
        report["baseline_drops"] = drops
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.check and drops:
        return 1
    return 0


def score_cases(rows: list[dict], release: Path, before_parser: Path | None) -> dict:
    wanted = {row["act_id"] for row in rows}
    lights = []
    full: dict[str, object] = {}
    for _name, payload in iter_members(release, "acts/"):
        act = json.loads(payload)
        canonical = str(act.get("canonical_id") or "")
        lights.append(_view(act, keep_text=False))
        if canonical in wanted:
            full[canonical] = _view(act, keep_text=True)
    missing = wanted - set(full)
    if missing:
        raise RuntimeError(f"phase4a acts missing from the release: {sorted(missing)}")
    index = CorpusIndex.from_acts(lights)
    extract = extract_references if before_parser is None else _load_extract(before_parser)
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for act_id, view in full.items():
        for ref in extract(view, index):
            article_eid, number = _unit_of(view, ref.source_eId)
            grouped[(act_id, article_eid, number)].append(
                {
                    "start": ref.start,
                    "end": ref.end,
                    "status": ref.status.value if ref.status else None,
                    "structure": ref.structure.model_dump(mode="json") if ref.structure else None,
                }
            )
    scorer = _scorer()
    report = scorer.score_predictions(rows, grouped)
    report["parser"] = "phase3" if before_parser else "phase4a"
    misses = []
    # Recompute misses for the report, capped.
    aligned = _align_ids(rows, grouped, scorer)
    for row in rows:
        if row["id"] not in aligned:
            misses.append({"id": row["id"], "tag": row["hard_case_tag"], "span": row["span"], "why": "unmatched"})
        elif not aligned[row["id"]]["structure"] or not aligned[row["id"]]["status"]:
            misses.append(
                {
                    "id": row["id"],
                    "tag": row["hard_case_tag"],
                    "span": row["span"],
                    "structure": aligned[row["id"]]["structure"],
                    "status": aligned[row["id"]]["status"],
                }
            )
    report["misses"] = misses[:25]
    report["miss_count"] = len(misses)
    return report


def _align_ids(rows, grouped, scorer):
    found = {}
    for gold_index, gold in enumerate(rows):
        if not gold["is_citation"]:
            continue
        key = (gold["act_id"], gold["source_eid"], gold["source_number"])
        for pred in grouped.get(key, []):
            size = scorer._intersection(gold, pred)
            if size and scorer._covers(gold, pred, size):
                found[gold["id"]] = {
                    "structure": pred["structure"] == gold["structure"],
                    "status": pred["status"] == gold["status"],
                }
                break
    return found


def _unit_of(view, source_eid: str):
    for article in view.articles:
        if article.eId == source_eid:
            return article.eId, None
        for number in article.numbers:
            if number.eId == source_eid:
                return article.eId, number.number
    raise KeyError(source_eid)


def _load_extract(path: Path):
    spec = importlib.util.spec_from_file_location("extract_phase3_score", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.extract_references


def _scorer():
    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations_phase4a", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    raise SystemExit(main())
