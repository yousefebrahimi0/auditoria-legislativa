"""Numbering integrity inside each numbering body.

Revoked articles occupy their number, so a gap that is only ``(Revogado.)`` is
not emitted. Unsplit n.º text is not treated as a n.º sequence. Findings stay
``candidate`` unless the caller has a Lean proof for that fault id.
"""

from __future__ import annotations

from legiaudit.detect.common import DISCLAIMER, evidence, finding_id
from legiaudit.detect.numbering_rules import alinea_faults, article_faults, looks_revoked, number_faults
from legiaudit.model.types import AuditFinding, FindingStatus, TaxonomyClass

_ARTICLE_KINDS = {"gap", "duplicate", "order", "suffix-malformed", "suffix-skip"}


def numbering_rows(act: dict) -> dict[str, list[dict]]:
    """Document-order rows per body, for the detector and for the Lean shard."""
    grouped: dict[str, list[dict]] = {}
    for article in act.get("articles") or []:
        number = str(article.get("number") or "")
        if not number.isdigit():
            continue
        body = str(article.get("body_id") or "")
        grouped.setdefault(body, []).append(
            {
                "eId": article.get("eId"),
                "number": number,
                "suffix": str(article.get("suffix") or ""),
                "revoked": looks_revoked(
                    article.get("text") or "",
                    article.get("epigrafe"),
                    str(article.get("state") or ""),
                ),
            }
        )
    return grouped


def numbering_findings(act: dict, release_sha: str, proved: set[str] | None = None) -> list[AuditFinding]:
    proved = proved or set()
    rows_by_body = numbering_rows(act)
    articles = list(act.get("articles") or [])
    found: list[AuditFinding] = []
    for body_id, rows in rows_by_body.items():
        for fault in article_faults(rows):
            found.append(_finding(act, body_id, fault, rows, release_sha, proved, source=_body_blurb(rows)))
    for article in articles:
        if article.get("numbers_split"):
            numbers = [str(item.get("number")) for item in article.get("numbers") or []]
            for fault in number_faults(numbers):
                found.append(
                    _finding(
                        act,
                        str(article.get("body_id") or ""),
                        fault,
                        [],
                        release_sha,
                        proved,
                        source=str(article.get("text") or ""),
                        eid=article.get("eId"),
                        quote=f"Artigo {article.get('number')}.º n.ºs {', '.join(numbers)}",
                    )
                )
        text = str(article.get("text") or "")
        for fault in alinea_faults(text):
            found.append(
                _finding(
                    act,
                    str(article.get("body_id") or ""),
                    fault,
                    [],
                    release_sha,
                    proved,
                    source=text,
                    eid=article.get("eId"),
                    quote=text.splitlines()[0][:180] if text else fault,
                )
            )
        if article.get("numbers_split"):
            for number in article.get("numbers") or []:
                ntext = str(number.get("text") or "")
                for fault in alinea_faults(ntext):
                    found.append(
                        _finding(
                            act,
                            str(article.get("body_id") or ""),
                            fault,
                            [],
                            release_sha,
                            proved,
                            source=ntext,
                            eid=number.get("eId"),
                            quote=ntext.splitlines()[0][:180] if ntext else fault,
                        )
                    )
    return found


def _finding(act, body_id, fault, rows, release_sha, proved, *, source, eid=None, quote=None) -> AuditFinding:
    kind = fault.split(":", 1)[0]
    editorial = {
        "suffix-malformed",
        "suffix-skip",
        "alinea-skip",
        "numero-gap",
        "numero-order",
        "numero-duplicate",
    }
    taxonomy = TaxonomyClass.editorial if kind in editorial else TaxonomyClass.consolidation_slip
    article_level = any(fault.startswith(f"{item}:") for item in _ARTICLE_KINDS)
    proved_here = article_level and _proof_key(act, body_id, fault) in proved
    status = FindingStatus.proven_in_lean if proved_here else FindingStatus.candidate
    label = quote or _quote(body_id, fault, rows)
    target = eid or _eid_for(fault, rows)
    return AuditFinding(
        id=finding_id("numbering_integrity", act["canonical_id"], body_id, fault, str(target or "")),
        detector="numbering_integrity",
        status=status,
        canonical_id=str(act.get("canonical_id")),
        eId=target,
        quote=label,
        taxonomy_class=taxonomy,
        reference_status=None,
        group_key=f"{act.get('canonical_id')}|{body_id}|{fault}",
        evidence=evidence(
            quote=label,
            source_text=source or label,
            dre_url=str(act.get("source_url") or ""),
            absence_proof=_absence(fault, rows) if kind == "gap" else None,
            target_text=None,
        ),
        corpus_release_sha256=release_sha,
        disclaimer=DISCLAIMER,
    )


def proof_key(canonical_id: str, body_id: str, fault: str) -> str:
    return f"{canonical_id}|{body_id}|{fault}"


def _proof_key(act, body_id, fault) -> str:
    return proof_key(str(act.get("canonical_id")), body_id, fault)


def _quote(body_id: str, fault: str, rows: list[dict]) -> str:
    kind, _, rest = fault.partition(":")
    if kind == "gap":
        return f"No corpo {body_id} falta o artigo {rest}.º."
    if kind == "duplicate":
        return f"No corpo {body_id} o artigo {rest}.º está repetido."
    if kind == "order":
        return f"No corpo {body_id} o artigo {rest}.º está fora de ordem."
    if kind == "suffix-skip":
        return f"No corpo {body_id} a série de sufixos salta {rest}."
    if kind == "suffix-malformed":
        return f"No corpo {body_id} o sufixo {rest} não é uma letra."
    return f"No corpo {body_id}: {fault}."


def _absence(fault: str, rows: list[dict]) -> str:
    present = sorted({int(row["number"]) for row in rows})
    revoked = sorted({int(row["number"]) for row in rows if row.get("revoked")})
    return (
        f"Present article numbers: {present}. "
        f"Numbers stored as revoked, which are not gaps: {revoked}. "
        f"Fault {fault} is a number with no stored article."
    )


def _eid_for(fault: str, rows: list[dict]) -> str | None:
    kind, _, rest = fault.partition(":")
    token = rest.split("-", 1)[0]
    if token.isdigit():
        for row in rows:
            if row["number"] == token:
                return row.get("eId")
    return rows[0].get("eId") if rows else None


def _body_blurb(rows: list[dict]) -> str:
    parts = []
    for row in rows[:30]:
        suffix = f"-{row['suffix']}" if row.get("suffix") else ""
        mark = " (Revogado.)" if row.get("revoked") else ""
        parts.append(f"{row['number']}{suffix}{mark}")
    return "Artigos: " + ", ".join(parts)
