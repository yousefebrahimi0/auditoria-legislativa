"""Build a blind recheck file from the citation benchmark.

Keeps only location fields and surrounding article text. Expected structure,
status, hard-case tag, provenance and unsure flags are stripped so a second
annotator cannot see the first annotator's answers.
"""

from __future__ import annotations

import json

from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_json

LOCATION_FIELDS = (
    "id",
    "act_id",
    "act_number",
    "source_eid",
    "source_article",
    "source_suffix",
    "source_number",
    "source_number_eid",
    "span",
    "span_start",
    "span_end",
    "sample_seed",
    "sample_key",
    "unit_sha256",
)
STRIPPED_FIELDS = (
    "is_citation",
    "hard_case_tag",
    "status",
    "structure",
    "provenance",
    "unsure",
)
WINDOW = 420
NEIGHBOUR_CHARS = 280


def main() -> None:
    root = repo_root()
    cases_path = root / "benchmark" / "citations.jsonl"
    out_dir = root / "benchmark" / "recheck"
    out_dir.mkdir(parents=True, exist_ok=True)
    acts = _load_acts()
    rows = [
        json.loads(line)
        for line in cases_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    blind = [_blind_row(row, acts) for row in rows]
    index_path = out_dir / "corpus_index.json"
    index_path.write_text(
        json.dumps(_corpus_index(acts), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    out_path = out_dir / "blind_input.jsonl"
    out_path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in blind), encoding="utf-8")
    print(f"wrote {len(blind)} cases to {out_path.relative_to(root)}")
    print(f"wrote corpus index to {index_path.relative_to(root)}")


def _load_acts() -> dict[str, dict]:
    acts = {}
    for path in sorted((data_dir() / "normalized" / "acts").glob("*.json.zst")):
        act = decompress_json(path.read_bytes())
        acts[act["canonical_id"]] = act
    return acts


def _blind_row(row: dict, acts: dict[str, dict]) -> dict:
    for field in STRIPPED_FIELDS:
        if field not in row:
            raise SystemExit(f"{row.get('id')}: missing field {field} to strip")
    blind = {field: row[field] for field in LOCATION_FIELDS}
    act = acts[row["act_id"]]
    article = next(item for item in act["articles"] if item["eId"] == row["source_eid"])
    if row["source_number"] is None:
        unit_text = article["text"]
    else:
        number = next(item for item in article["numbers"] if item["number"] == row["source_number"])
        unit_text = number["text"]
    start, end = row["span_start"], row["span_end"]
    if unit_text[start:end] != row["span"]:
        raise SystemExit(f"{row['id']}: span does not match unit text")
    bodies = list(act.get("numbering_bodies") or [])
    body_id = article["body_id"]
    same_body = [item for item in act["articles"] if item["body_id"] == body_id]
    index = next(i for i, item in enumerate(same_body) if item["eId"] == article["eId"])
    prev_art = same_body[index - 1] if index else None
    next_art = same_body[index + 1] if index + 1 < len(same_body) else None
    window_start = max(0, start - WINDOW)
    window_end = min(len(unit_text), end + WINDOW)
    blind.update(
        {
            "act_title": act.get("title"),
            "approved_title": act.get("approved_title") or None,
            "speaker_body_id": body_id,
            "speaker_body_kind": next((body["kind"] for body in bodies if body["id"] == body_id), None),
            "speaker_body_title": next((body.get("title") for body in bodies if body["id"] == body_id), None),
            "speaker_article_label": article.get("label"),
            "speaker_article_epigrafe": article.get("epigrafe"),
            "speaker_article_state": article.get("state"),
            "speaker_article_dre_notes": list(article.get("dre_notes") or []),
            "numbering_bodies": [
                {
                    "id": body["id"],
                    "kind": body["kind"],
                    "title": body.get("title"),
                    "article_count": sum(1 for item in act["articles"] if item["body_id"] == body["id"]),
                }
                for body in bodies
            ],
            "unit_text": unit_text,
            "span_window": unit_text[window_start:window_end],
            "span_window_start": window_start,
            "previous_article": _neighbour(prev_art),
            "next_article": _neighbour(next_art),
            "article_numbers": [
                {"number": item["number"], "eId": item["eId"], "text": (item.get("text") or "")[:NEIGHBOUR_CHARS]}
                for item in (article.get("numbers") or [])
            ],
        }
    )
    return blind


def _neighbour(article: dict | None) -> dict | None:
    if article is None:
        return None
    text = article.get("text") or ""
    if not text.strip() and article.get("numbers"):
        text = article["numbers"][0].get("text") or ""
    return {
        "eId": article["eId"],
        "label": article.get("label"),
        "number": article.get("number"),
        "suffix": article.get("suffix"),
        "state": article.get("state"),
        "epigrafe": article.get("epigrafe"),
        "text": text[:NEIGHBOUR_CHARS],
    }


def _corpus_index(acts: dict[str, dict]) -> list[dict]:
    rows = []
    for act in acts.values():
        rows.append(
            {
                "canonical_id": act["canonical_id"],
                "number": act.get("number"),
                "title": act.get("title"),
                "approved_title": act.get("approved_title") or None,
            }
        )
    rows.sort(key=lambda item: item["canonical_id"])
    return rows


if __name__ == "__main__":
    main()
