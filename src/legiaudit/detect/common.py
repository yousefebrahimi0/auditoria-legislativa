"""Shared pieces of a candidate finding."""

from __future__ import annotations

import hashlib

from legiaudit.model.types import EvidencePack, FindingStatus, RelationEvidence

DISCLAIMER = "Candidate finding, AI-generated, not lawyer-reviewed."
FALSE_ALARM_NOTES = {
    "reference_redirected",
    "saving_clause",
    "repealing_clause",
    "quoted_amending_text",
    "spent_provision",
    "regional_application",
}


def finding_id(*parts: str) -> str:
    blob = "\n".join(parts)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


def evidence(
    *,
    quote: str,
    source_text: str,
    dre_url: str,
    target_text: str | None = None,
    absence_proof: str | None = None,
    relations: list[dict] | None = None,
    span_start: int | None = None,
    span_end: int | None = None,
) -> EvidencePack:
    rows = []
    for row in (relations or [])[:5]:
        rows.append(
            RelationEvidence(
                id=_str(row.get("id")),
                type=_str(row.get("type")),
                source_canonical_id=_str(row.get("source_canonical_id")),
                target_canonical_id=_str(row.get("target_canonical_id")),
                effective_date=_str(row.get("effective_date")),
                affected_label=_str(row.get("affected_label")),
            )
        )
    return EvidencePack(
        quote=quote[:500],
        source_text=_clip(source_text),
        target_text=_clip(target_text) if target_text else None,
        absence_proof=absence_proof,
        relation_rows=rows,
        dre_url=dre_url,
        span_start=span_start,
        span_end=span_end,
    )


def candidate_status() -> FindingStatus:
    return FindingStatus.candidate


def _clip(text: str | None, limit: int = 700) -> str:
    raw = (text or "").strip()
    if len(raw) <= limit:
        return raw
    return raw[: limit - 1].rstrip() + "…"


def _str(value) -> str | None:
    if value is None:
        return None
    return str(value)
