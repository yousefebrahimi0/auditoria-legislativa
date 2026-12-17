"""Score the Phase 4a recall sample.

Gold rows are benchmark/recall_sample/citations.jsonl. A later run fails when
precision, recall, structure or status, overall or in a stratum, falls below
the recorded baseline.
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
    parser = argparse.ArgumentParser(description="Score the recall sample")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--baseline", type=Path, default=None)
    parser.add_argument("--release", type=Path, default=repo_root() / "corpus" / "releases" / "2026-12-17")
    args = parser.parse_args(argv)
    path = repo_root() / "benchmark" / "recall_sample" / "citations.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = score_rows(rows, args.release)
    drops: list[str] = []
    if args.baseline is not None:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        for key in ("precision", "recall", "structure", "status"):
            if report[key] + 1e-9 < float(baseline[key]):
                drops.append(f"{key} {report[key]} < {baseline[key]}")
        for tag, bucket in (baseline.get("by_tag") or {}).items():
            current = report["by_tag"].get(tag)
            if current is None:
                continue
            for key in ("recall", "structure_accuracy", "status_accuracy"):
                if bucket.get(key) is None or current.get(key) is None:
                    continue
                if current[key] + 1e-9 < float(bucket[key]):
                    drops.append(f"{tag}.{key} {current[key]} < {bucket[key]}")
        report["baseline_drops"] = drops
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.check and drops:
        return 1
    return 0


def score_rows(rows: list[dict], release: Path) -> dict:
    wanted = {row["act_id"] for row in rows}
    lights = []
    full: dict[str, object] = {}
    for _name, payload in iter_members(release, "acts/"):
        act = json.loads(payload)
        canonical = str(act.get("canonical_id") or "")
        lights.append(_view(act, keep_text=False))
        if canonical in wanted:
            full[canonical] = _view(act, keep_text=True)
    index = CorpusIndex.from_acts(lights)
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for act_id, view in full.items():
        for ref in extract_references(view, index):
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
    report["set"] = "benchmark/recall_sample/citations.jsonl"
    report["articles"] = len({(row["act_id"], row["source_eid"]) for row in rows})
    return report


def _unit_of(view, source_eid: str):
    for article in view.articles:
        if article.eId == source_eid:
            return article.eId, None
        for number in article.numbers:
            if number.eId == source_eid:
                return article.eId, number.number
    raise KeyError(source_eid)


def _scorer():
    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations_recall", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    sys.exit(main())
