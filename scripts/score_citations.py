"""Score the citation parser against the frozen benchmark.

Predictions that do not overlap a benchmark span are out of scope.
Thresholds are the ones documented in benchmark/README.md.
Do not change parser code to chase this set; check held-out cases instead.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.model.types import Act
from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_json

MIN_PRECISION = 0.85
MIN_RECALL = 0.80
MIN_STRUCTURE = 0.75
MIN_STATUS = 0.75
_GOLD_COVER = 0.70
_PRED_COVER = 0.45


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score citation extraction against benchmark/citations.jsonl")
    parser.add_argument("--check", action="store_true", help="Exit 1 when a threshold is missed")
    parser.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="JSON with precision, recall, structure and status. Fail when a score is lower.",
    )
    args = parser.parse_args(argv)
    report = score()
    baseline_ok = True
    if args.baseline is not None:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        drops = []
        for key in ("precision", "recall", "structure", "status"):
            if report[key] + 1e-9 < float(baseline[key]):
                drops.append(f"{key} {report[key]} < baseline {baseline[key]}")
        report["baseline"] = {key: baseline[key] for key in ("precision", "recall", "structure", "status")}
        report["baseline_drops"] = drops
        baseline_ok = not drops
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.check and (not report["passes"] or not baseline_ok):
        return 1
    return 0


def score() -> dict:
    rows = [
        json.loads(line)
        for line in (repo_root() / "benchmark" / "citations.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    # The benchmark was drawn from the prototype and the citation sample.
    # Later corpora (the contract gate, the full crawl) must not flip a
    # not_ingested gold status by merely sitting in the same directory.
    corpus_ids = _benchmark_corpus_ids()
    acts = {
        act.canonical_id: act
        for path in (data_dir() / "normalized" / "acts").glob("*.json.zst")
        for act in [Act.model_validate(decompress_json(path.read_bytes()))]
        if act.canonical_id in corpus_ids
    }
    index = CorpusIndex.from_acts(list(acts.values()))
    predictions = _predictions(acts, index, rows)
    return score_predictions(rows, predictions)


def score_predictions(rows: list[dict], predictions: dict) -> dict:
    pairs, false_positives, matched_gold = _align(rows, predictions)
    positives = [row for row in rows if row["is_citation"]]
    hits = len(pairs)
    recall = hits / len(positives) if positives else 0.0
    precision = hits / (hits + false_positives) if hits + false_positives else 1.0
    structure_hits = sum(1 for pair in pairs if pair["structure"])
    status_hits = sum(1 for pair in pairs if pair["status"])
    structure = structure_hits / hits if hits else 0.0
    status = status_hits / hits if hits else 0.0
    by_tag = _by_tag(rows, pairs, matched_gold)
    passes = precision >= MIN_PRECISION and recall >= MIN_RECALL and structure >= MIN_STRUCTURE and status >= MIN_STATUS
    return {
        "cases": len(rows),
        "positives": len(positives),
        "matched": hits,
        "false_positives": false_positives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "structure": round(structure, 4),
        "status": round(status, 4),
        "thresholds": {
            "precision": MIN_PRECISION,
            "recall": MIN_RECALL,
            "structure": MIN_STRUCTURE,
            "status": MIN_STATUS,
        },
        "passes": passes,
        "by_tag": by_tag,
    }


def _benchmark_corpus_ids() -> set[str]:
    ids: set[str] = set()
    for tag in ("prototype-3acts", "citation-sample"):
        path = data_dir() / "manifests" / f"{tag}.jsonl"
        for line in path.read_bytes().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("role") == "normalized" and row.get("canonical_id"):
                ids.add(row["canonical_id"])
    if not ids:
        raise RuntimeError("Benchmark corpus manifests have no normalised acts")
    return ids


def _predictions(acts, index, rows) -> dict[tuple, list[dict]]:
    needed_acts = {row["act_id"] for row in rows}
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for act_id in needed_acts:
        for ref in extract_references(acts[act_id], index):
            article_eid, number = _unit_of(acts[act_id], ref.source_eId)
            grouped[(act_id, article_eid, number)].append(
                {
                    "start": ref.start,
                    "end": ref.end,
                    "status": ref.status.value if ref.status else None,
                    "structure": ref.structure.model_dump(mode="json") if ref.structure else None,
                }
            )
    return grouped


def _unit_of(act: Act, source_eid: str) -> tuple[str, str | None]:
    for article in act.articles:
        if article.eId == source_eid:
            return article.eId, None
        for number in article.numbers:
            if number.eId == source_eid:
                return article.eId, number.number
    raise KeyError(source_eid)


def _align(rows, predictions):
    pairs = []
    matched_gold = set()
    used_preds = set()
    candidates = []
    for gold_index, gold in enumerate(rows):
        if not gold["is_citation"]:
            continue
        key = (gold["act_id"], gold["source_eid"], gold["source_number"])
        for pred_index, pred in enumerate(predictions.get(key, [])):
            size = _intersection(gold, pred)
            if size and _covers(gold, pred, size):
                candidates.append((size, gold_index, pred_index, key))
    candidates.sort(reverse=True)
    for _size, gold_index, pred_index, key in candidates:
        if gold_index in matched_gold or (key, pred_index) in used_preds:
            continue
        gold = rows[gold_index]
        pred = predictions[key][pred_index]
        pairs.append(
            {
                "id": gold["id"],
                "tag": gold["hard_case_tag"],
                "structure": pred["structure"] == gold["structure"],
                "status": pred["status"] == gold["status"],
            }
        )
        matched_gold.add(gold_index)
        used_preds.add((key, pred_index))
    false_positives = 0
    for gold_index, gold in enumerate(rows):
        key = (gold["act_id"], gold["source_eid"], gold["source_number"])
        for pred_index, pred in enumerate(predictions.get(key, [])):
            if (key, pred_index) in used_preds:
                continue
            if _intersection(gold, pred) <= 0:
                continue
            if not gold["is_citation"] or not _covers(gold, pred, _intersection(gold, pred)):
                false_positives += 1
                used_preds.add((key, pred_index))
    return pairs, false_positives, matched_gold


def _by_tag(rows, pairs, matched_gold) -> dict:
    support = defaultdict(int)
    for row in rows:
        if row["is_citation"]:
            support[row["hard_case_tag"]] += 1
    buckets = {
        tag: {"support": count, "matched": 0, "structure": 0, "status": 0} for tag, count in sorted(support.items())
    }
    for pair in pairs:
        bucket = buckets[pair["tag"]]
        bucket["matched"] += 1
        bucket["structure"] += int(pair["structure"])
        bucket["status"] += int(pair["status"])
    for bucket in buckets.values():
        matched = bucket["matched"]
        support_n = bucket["support"]
        bucket["recall"] = round(matched / support_n, 4) if support_n else None
        bucket["structure_accuracy"] = round(bucket["structure"] / matched, 4) if matched else None
        bucket["status_accuracy"] = round(bucket["status"] / matched, 4) if matched else None
    return buckets


def _intersection(gold, pred) -> int:
    return max(0, min(gold["span_end"], pred["end"]) - max(gold["span_start"], pred["start"]))


def _covers(gold, pred, size: int) -> bool:
    gold_len = gold["span_end"] - gold["span_start"]
    pred_len = pred["end"] - pred["start"]
    if gold_len <= 0 or pred_len <= 0:
        return False
    return size / gold_len >= _GOLD_COVER and size / pred_len >= _PRED_COVER


if __name__ == "__main__":
    sys.exit(main())
