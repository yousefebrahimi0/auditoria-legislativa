"""Map a DRE modification timeline onto relation rows.

DRE verbs that are not in the core set (a suspension, a note, an entry into
force) are kept as their own relation types. Collapsing them into 'repeals'
would hide the distinction the temporal checks need.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime
from typing import Any

from legiaudit.model.types import Provenance, Relation, RelationType

SENTINEL_YEAR = 1901

NOTE_TO_TYPE = {
    "altera": RelationType.amends,
    "adita": RelationType.amends,
    "revoga": RelationType.repeals,
    "retifica": RelationType.rectifies,
    "rectifica": RelationType.rectifies,
    "republica": RelationType.republishes,
    "republicacao": RelationType.republishes,
    "suspende": RelationType.suspends,
    "nota": RelationType.amendment_note,
    "entrada vigor": RelationType.entry_into_force,
}


def relations_from_timeline(
    timeline: dict[str, Any],
    *,
    target_canonical_id: str,
    provenance: Provenance,
    version_token: str,
    sitemap_lastmod: date | None,
) -> list[Relation]:
    rows: list[Relation] = []
    seen: set[str] = set()
    acts = ((timeline.get("ModificacoesList") or {}).get("List")) or []
    for act in acts:
        if act.get("IsDiplomaOriginal"):
            continue
        source_type = str(act.get("TipoDiploma") or "")
        source_number = str(act.get("Numero") or "")
        source_dr_id = str(act.get("DiplomaLegisId") or "") or None
        source_label = str(act.get("Title") or source_type or source_number)
        source_url = _abs(act.get("LinkSitemap"))
        source_id = _source_id(source_type, source_number, source_dr_id)
        publication = _date(act.get("DataPublicacao"))
        changes = ((act.get("ModificacaoList") or {}).get("List")) or []
        if not changes:
            changes = [{}]
        for change in changes:
            note = str(change.get("TipoModificacao") or "Nota")
            relation_type = _relation_type(source_type, note)
            affected = change.get("IdentificacaoFragmento") or change.get("FragmentoDestinoModificacao")
            path = change.get("PathDestinoModificacao") or None
            effective = _date(change.get("DataEntradaVigor"))
            fragment_version = change.get("FragmentoVersaoDestinoId")
            if fragment_version in (None, "", "0", 0):
                fragment_version = None
            # Epigrafe and ConsolidacaoFragmentoIndexOrdem are not stored. Rows that
            # differ only in those fields, and rows that are copied verbatim, share
            # this identity and are emitted once. First occurrence wins; the sort
            # below is stable.
            identity = relation_identity(
                target_canonical_id=target_canonical_id,
                source_canonical_id=source_id,
                relation_type=relation_type.value,
                note=note,
                affected=str(affected or ""),
                path=str(path or ""),
                effective=effective.isoformat() if effective else "",
                fragment_version=str(fragment_version or ""),
            )
            if identity in seen:
                continue
            seen.add(identity)
            rows.append(
                Relation(
                    id=relation_id(identity),
                    type=relation_type,
                    dre_note=note,
                    source_canonical_id=source_id,
                    source_label=source_label,
                    source_type=source_type or None,
                    source_number=source_number or None,
                    source_dr_id=source_dr_id,
                    source_url=source_url,
                    target_canonical_id=target_canonical_id,
                    publication_date=publication,
                    effective_date=effective,
                    affected_label=str(affected) if affected else None,
                    affected_path=str(path) if path else None,
                    target_fragment_version_id=str(fragment_version) if fragment_version else None,
                    version_token=version_token,
                    sitemap_lastmod=sitemap_lastmod,
                    provenance=provenance,
                )
            )
    rows.sort(key=lambda row: (row.target_canonical_id, row.type.value, row.source_canonical_id, row.id))
    return rows


def relation_identity(
    *,
    target_canonical_id: str,
    source_canonical_id: str,
    relation_type: str,
    note: str,
    affected: str,
    path: str,
    effective: str,
    fragment_version: str,
) -> str:
    return "|".join(
        [
            target_canonical_id,
            source_canonical_id,
            relation_type,
            note,
            affected,
            path,
            effective,
            fragment_version,
        ]
    )


def relation_id(identity: str) -> str:
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]


def retag_relation(row: dict[str, Any], target_canonical_id: str) -> dict[str, Any]:
    """Point a stored relation at another canonical id and recompute its id."""
    updated = dict(row)
    updated["target_canonical_id"] = target_canonical_id
    effective = updated.get("effective_date") or ""
    fragment = updated.get("target_fragment_version_id") or ""
    identity = relation_identity(
        target_canonical_id=target_canonical_id,
        source_canonical_id=str(updated.get("source_canonical_id") or ""),
        relation_type=str(updated.get("type") or ""),
        note=str(updated.get("dre_note") or ""),
        affected=str(updated.get("affected_label") or ""),
        path=str(updated.get("affected_path") or ""),
        effective=str(effective),
        fragment_version=str(fragment),
    )
    updated["id"] = relation_id(identity)
    return updated


def _relation_type(source_type: str, note: str) -> RelationType:
    if "tribunal constitucional" in source_type.lower():
        return RelationType.declared_unconstitutional_fog
    key = _fold(note)
    return NOTE_TO_TYPE.get(key, RelationType.amendment_note)


def _source_id(source_type: str, number: str, dr_id: str | None) -> str:
    """pt:{type}:{number}:dr{id}. An empty number becomes the token unnumbered.

    Declarações de retificação often have no Numero. The id still has to carry
    a number token so it stays one well-formed path.
    """
    slug = _fold(source_type).replace(" ", "-") or "ato"
    slug = re.sub(r"[^a-z0-9-]", "", slug) or "ato"
    token = re.sub(r"\s+", "", number).replace(":", "-")
    if not token:
        token = "unnumbered"
    ident = re.sub(r"\s+", "", dr_id or "") or "unknown"
    return f"pt:{slug}:{token}:dr{ident}"


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    stripped = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped).strip().lower()


def _date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None
    if parsed.year < SENTINEL_YEAR:
        return None
    return parsed


def _abs(path: Any) -> str | None:
    if not isinstance(path, str) or not path.strip():
        return None
    if path.startswith("http"):
        return path
    return "https://diariodarepublica.pt" + (path if path.startswith("/") else "/" + path)


def fetched_at_of(provenance: Provenance) -> datetime:
    return provenance.fetched_at
