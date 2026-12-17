"""Score the parser on the hand-checked held-out set.

The frozen benchmark is not read here. Cases were drawn from the 2026-12-17
release by hash and checked against the act text.
"""

import hashlib
import json

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.model.types import Act
from legiaudit.parse.release_io import iter_members
from legiaudit.paths import repo_root


def _rows():
    path = repo_root() / "benchmark" / "heldout" / "targeted.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _acts(wanted: set[str]) -> dict[str, Act]:
    found: dict[str, Act] = {}
    release = repo_root() / "corpus" / "releases" / "2026-12-17"
    for _name, payload in iter_members(release, "acts/"):
        raw = json.loads(payload)
        if raw.get("canonical_id") in wanted:
            found[raw["canonical_id"]] = Act.model_validate(raw)
            if len(found) == len(wanted):
                break
    missing = wanted - set(found)
    assert not missing, missing
    return found


def _unit(act: Act, eid: str) -> str:
    for article in act.articles:
        if article.eId == eid:
            return article.text
        for number in article.numbers:
            if number.eId == eid:
                return number.text
    raise KeyError(eid)


def test_blind_spans_still_match_the_release_text():
    path = repo_root() / "benchmark" / "heldout" / "blind.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) >= 80
    assert sum(1 for row in rows if not row["is_citation"]) >= 10
    acts = _acts({row["act_id"] for row in rows})
    for row in rows:
        text = _unit(acts[row["act_id"]], row["unit_eid"])
        assert text[row["span_start"] : row["span_end"]] == row["span"]
        assert hashlib.sha256(text.encode("utf-8")).hexdigest() == row["unit_sha256"]


def test_heldout_spans_still_match_the_release_and_the_parser():
    rows = _rows()
    wanted = {row["act_id"] for row in rows}
    wanted.update(
        row["structure"]["target_act"]
        for row in rows
        if row.get("structure") and str(row["structure"]["target_act"]).startswith("eli/")
    )
    acts = _acts(wanted)
    index = CorpusIndex.from_acts(list(acts.values()))
    for row in rows:
        text = _unit(acts[row["act_id"]], row["source_eid"])
        assert text[row["span_start"] : row["span_end"]] == row["span"]
        assert hashlib.sha256(text.encode("utf-8")).hexdigest() == row["unit_sha256"]
        refs = [
            ref
            for ref in extract_references(acts[row["act_id"]], index)
            if ref.source_eId == row["source_eid"]
            and ref.start is not None
            and ref.end is not None
            and ref.start < row["span_end"]
            and ref.end > row["span_start"]
        ]
        if not row["is_citation"]:
            assert refs == [], [ref.raw for ref in refs]
            continue
        assert len(refs) == 1, [(ref.raw, ref.status) for ref in refs]
        pred = refs[0]
        assert pred.status is not None and pred.status.value == row["status"]
        assert pred.structure is not None
        expected = row["structure"]
        assert pred.structure.target_act == expected["target_act"]
        assert pred.structure.numbering_body == expected["numbering_body"]
        assert pred.structure.relative == expected["relative"]
        got = []
        for selector in pred.structure.selectors:
            got.append({key: value for key, value in selector.model_dump().items() if value is not None})
        assert got == expected["selectors"]
