"""Turn a DRE consolidated fragment tree into numbering bodies, divisions and articles.

Numbers (n.º) are not separate fragments in DRE. They are split out of article
text only when the text is a clean sequence that starts at 1. Anything else
stays as article text so a bad split is not presented as structure.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from html import unescape
from typing import Any

from legiaudit.model.types import (
    Act,
    Article,
    ContentUnit,
    Division,
    NumberingBody,
    NumberingBodyKind,
    ProvisionNumber,
    ProvisionState,
    RawArtifact,
    StructureNote,
)
from legiaudit.normalize.numbering import explain_numbering

TABLE_RE = re.compile(r"<table\b", re.IGNORECASE)
TABLE_BLOCK_RE = re.compile(r"<table\b.*?</table>", re.IGNORECASE | re.DOTALL)
CELL_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
MAX_CELLS = 80
MAX_CELL_CHARS = 500

ARTICLE_RE = re.compile(r"^artigo\s+(\d+)\.º(?:-([A-Za-z]+))?$", re.IGNORECASE)
ARTICLE_UNICO_RE = re.compile(r"^artigo\s+único\.?$", re.IGNORECASE)
NUMBER_RE = re.compile(r"(?m)^(\d+)\s*[-–—]\s+")
APPROVAL_RE = re.compile(
    r"(?:é|e)\s+aprovad[oa]s?\s+(?:o|a|os|as)\s+(.+?)(?:,|\s+que\b|\s+publicado|\.)",
    re.IGNORECASE,
)
TAG_RE = re.compile(r"<[^>]+>")
HREF_RE = re.compile(r"""<a\b[^>]*\bhref=["']([^"']+)["'][^>]*>""", re.IGNORECASE)
SENTINEL_YEAR = 1901

DIVISION_KINDS: tuple[tuple[str, str], ...] = (
    ("subsecção", "subseccao"),
    ("subseção", "subseccao"),
    ("secção", "seccao"),
    ("seção", "seccao"),
    ("capítulo", "capitulo"),
    ("capitulo", "capitulo"),
    ("título", "titulo"),
    ("titulo", "titulo"),
    ("divisão", "divisao"),
    ("divisao", "divisao"),
    ("livro", "livro"),
    ("parte", "parte"),
    ("anexo", "anexo"),
    ("mapa", "mapa"),
    ("quadro", "quadro"),
    ("tabela", "tabela"),
)

STATE_BY_VERSAO = {
    "6": ProvisionState.in_force,
    "4": ProvisionState.repealed,
    "2": ProvisionState.suspended,
}
# "(Revogado.)", "(Revogado)", "Revogado." and the same words with different case or spacing.
_REVOKED_EPIGRAPH = re.compile(r"^\(?\s*revogado\.?\s*\)?\.?$", re.IGNORECASE)
REPEAL_INFERRED_NOTE = (
    "Status inferred as repealed from the epigraph {epigraph}; "
    "DRE marks the article in force and the text is empty."
)


def build_act(
    *,
    bundle: dict[str, Any],
    artifacts: list[RawArtifact],
    canonical_id: str,
    eli: str | None,
    eli_url: str | None,
    eli_type: str | None,
    region: str,
    sitemap_lastmod: date | None,
) -> Act:
    diploma = bundle["diploma"]
    tree = bundle["tree"]
    detail = (diploma.get("ConsolidadaConteudoDetalhe") or {})
    legis = detail.get("DiplomaLegis") or {}
    frag = detail.get("DiplomaFrag") or {}
    items = ((tree.get("LegConsBase") or {}).get("List")) or []
    bodies, divisions, articles, structure_notes = _structure(items)
    title = _clean(legis.get("ConteudoTitle") or frag.get("ConteudoTitle") or bundle["key"])
    approved = _approved_title(articles)
    publication = _date(legis.get("DataPublicacao"))
    consolidation = _date(tree.get("DataUltimaConsolidada"))
    fetched_at = datetime.fromisoformat(bundle["fetched_at"])
    return Act(
        canonical_id=canonical_id,
        eli=eli,
        eli_url=eli_url or (frag.get("ELI") or None),
        type_slug=bundle["tipo"],
        eli_type=eli_type,
        number=str(legis.get("Numero") or ""),
        year=int(bundle["year"]) if bundle.get("year") else None,
        region=region,  # type: ignore[arg-type]
        title=title,
        approved_title=approved,
        designacao=_clean(frag.get("Designacao")) or None,
        sumario=_clean(legis.get("Sumario")) or None,
        issuer=_clean(legis.get("Emissor")) or None,
        series=_clean((detail.get("Serie") or {}).get("Nome")) or None,
        publication_date=publication,
        consolidation_date=consolidation,
        dre_consolidation_state_id=_str_or_none(frag.get("DiplomaConsolidacaoEstadoId")),
        dr_diploma_legis_id=str(legis.get("Id") or ""),
        dr_diploma_frag_id=str(bundle["frag_id"]),
        consolidated_key=str(bundle["key"]),
        source_url=bundle["page_url"],
        version_token=str(bundle["version_token"]),
        sitemap_lastmod=sitemap_lastmod,
        fetched_at=fetched_at,
        numbering_bodies=bodies,
        divisions=divisions,
        articles=articles,
        references=[],
        source_fragment_ids=source_fragment_ids(items),
        source_article_ids=source_article_ids(items),
        content_units=content_units_from_items(items),
        numbering_notes=explain_numbering(articles),
        structure_notes=structure_notes,
        artifacts=artifacts,
    )


def _structure(
    items: list[dict[str, Any]],
) -> tuple[list[NumberingBody], list[Division], list[Article], list[StructureNote]]:
    by_id: dict[str, dict[str, Any]] = {}
    children: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        fragment = item.get("ConsolidacaoFragmento") or {}
        fragment_id = str(fragment.get("Id") or "")
        if not fragment_id:
            continue
        by_id[fragment_id] = item
        parent = str(fragment.get("PaiId") or "0")
        children[parent].append(item)
    for kids in children.values():
        kids.sort(key=lambda item: _order(item))

    roots = [item for item in items if str((item.get("ConsolidacaoFragmento") or {}).get("PaiId") or "0") in {"0", ""}]
    roots.sort(key=_order)
    if not roots and items:
        roots = [items[0]]

    bodies: list[NumberingBody] = []
    divisions: list[Division] = []
    articles: list[Article] = []
    structure_notes: list[StructureNote] = []
    used_eids: set[str] = set()
    seen_ids: set[str] = set()
    annex_n = 0
    table_n = 0

    def fresh_eid(base: str) -> str:
        eid = base
        n = 2
        while eid in used_eids:
            eid = f"{base}__{n}"
            n += 1
        used_eids.add(eid)
        return eid

    def new_body(kind: NumberingBodyKind, title: str, fragment_id: str) -> NumberingBody:
        nonlocal annex_n, table_n
        if kind is NumberingBodyKind.approving_decree:
            body_id = "dec"
        elif kind is NumberingBodyKind.annex:
            annex_n += 1
            body_id = "anx" if annex_n == 1 else f"anx_{annex_n}"
        elif kind is NumberingBodyKind.table:
            table_n += 1
            body_id = f"tab_{table_n}"
        else:
            body_id = f"body_{len(bodies) + 1}"
        body = NumberingBody(id=body_id, kind=kind, title=title, root_fragment_id=fragment_id)
        bodies.append(body)
        return body

    root_id = roots[0]["ConsolidacaoFragmento"]["Id"] if roots else None
    decree = new_body(NumberingBodyKind.approving_decree, "Decreto aprovador", root_id)

    def walk(
        item: dict[str, Any],
        parent_eid: str | None,
        parent_kind: str | None,
        body: NumberingBody,
    ) -> None:
        fragment = item.get("ConsolidacaoFragmento") or {}
        version = item.get("FragmentoVersao") or {}
        label = _clean(fragment.get("Name") or version.get("Tituo") or "")
        fragment_id = str(fragment.get("Id"))
        seen_ids.add(fragment_id)
        parent_fragment = _parent_fragment_id(fragment)
        own_body = body
        kind_name = _division_kind(label)
        article = _article_parts(label)
        if kind_name == "anexo" or bool(fragment.get("IsAnexo")) and kind_name in {None, "anexo"}:
            if _is_annex_heading(label, fragment):
                own_body = new_body(NumberingBodyKind.annex, label or "Anexo", fragment_id)
                kind_name = "anexo"
        elif kind_name in {"mapa", "quadro", "tabela"}:
            own_body = new_body(NumberingBodyKind.table, label, fragment_id)
        elif (
            article is None
            and parent_kind == "diploma"
            and (kind_name or "outro") not in {"assinatura", "preambulo", "diploma"}
        ):
            # The Penal Code is headed "CÓDIGO PENAL", not "Anexo", but it is still
            # a second article sequence published with the approving decree.
            own_body = new_body(NumberingBodyKind.annex, label or "Anexo", fragment_id)
        notes = _notes(item)
        state = _state(version.get("VersaoEstadoId"))
        entry = _date(version.get("DataEntradaVigor"))
        epigrafe = _clean(version.get("Epigrafe") or fragment.get("Epigrafe")) or None
        if article is not None:
            number, suffix = article
            base = f"{own_body.id}__art_{number}"
            if suffix:
                base += f"-{suffix}"
            eid = fresh_eid(base)
            text = _clean_text(version.get("Texto") or "")
            state, notes = _infer_repealed_epigraph(state, text, epigrafe, notes)
            chapeau, numbers, split = _split_numbers(text, eid)
            articles.append(
                Article(
                    eId=eid,
                    body_id=own_body.id,
                    parent_eId=parent_eid,
                    label=label,
                    number=number,
                    suffix=suffix,
                    epigrafe=epigrafe,
                    text=chapeau if split else text,
                    numbers=numbers,
                    numbers_split=split,
                    state=state,
                    versao_estado_id=_str_or_none(version.get("VersaoEstadoId")),
                    entry_into_force=entry,
                    dre_notes=notes,
                    source_fragment_id=fragment_id,
                    source_parent_fragment_id=parent_fragment,
                )
            )
            next_parent = eid
        else:
            kind = kind_name or "outro"
            stored_label, base = division_eid_base(own_body.id, kind, label)
            eid = fresh_eid(base)
            divisions.append(
                Division(
                    eId=eid,
                    body_id=own_body.id,
                    parent_eId=parent_eid,
                    kind=kind,
                    label=stored_label,
                    epigrafe=epigrafe,
                    text=_clean_text(version.get("Texto") or "") or None,
                    state=state,
                    versao_estado_id=_str_or_none(version.get("VersaoEstadoId")),
                    entry_into_force=entry,
                    dre_notes=notes,
                    source_fragment_id=fragment_id,
                    source_parent_fragment_id=parent_fragment,
                )
            )
            next_parent = eid
        child_kind = None if article is not None else (kind_name or "outro")
        for child in children.get(fragment_id, []):
            walk(child, next_parent, child_kind, own_body)

    for root in roots:
        walk(root, None, None, decree)
    for item in items:
        fragment = item.get("ConsolidacaoFragmento") or {}
        fragment_id = str(fragment.get("Id") or "")
        if not fragment_id or fragment_id in seen_ids:
            continue
        parent_fragment = _parent_fragment_id(fragment)
        structure_notes.append(
            StructureNote(
                fragment_id=fragment_id,
                parent_fragment_id=parent_fragment,
                reason="DRE parent fragment is not linked from a root of this tree.",
            )
        )
        walk(item, None, None, decree)
    if not any(body.kind is NumberingBodyKind.approving_decree for body in bodies):
        bodies.insert(0, decree)
    return bodies, divisions, articles, structure_notes


def _parent_fragment_id(fragment: dict[str, Any]) -> str | None:
    parent = str(fragment.get("PaiId") or "0")
    if parent in {"", "0"}:
        return None
    return parent


def source_fragment_ids(items: list[dict[str, Any]]) -> list[str]:
    found: list[str] = []
    for item in items:
        fragment = item.get("ConsolidacaoFragmento") or {}
        fragment_id = str(fragment.get("Id") or "")
        if fragment_id:
            found.append(fragment_id)
    return found


def source_article_ids(items: list[dict[str, Any]]) -> list[str]:
    found: list[str] = []
    for item in items:
        fragment = item.get("ConsolidacaoFragmento") or {}
        version = item.get("FragmentoVersao") or {}
        fragment_id = str(fragment.get("Id") or "")
        if not fragment_id:
            continue
        label = _clean(fragment.get("Name") or version.get("Tituo") or "")
        if _article_parts(label):
            found.append(fragment_id)
    return found


def content_units_from_items(items: list[dict[str, Any]]) -> list[ContentUnit]:
    units: list[ContentUnit] = []
    for item in items:
        fragment = item.get("ConsolidacaoFragmento") or {}
        version = item.get("FragmentoVersao") or {}
        fragment_id = str(fragment.get("Id") or "")
        if not fragment_id:
            continue
        label = _clean(fragment.get("Name") or version.get("Tituo") or "")
        raw = str(version.get("Texto") or "")
        cleaned = _clean_text(raw)
        lowered = label.lower()
        is_article = _article_parts(label) is not None
        is_annex = lowered.startswith("anexo") or (bool(fragment.get("IsAnexo")) and not is_article)
        is_table = lowered.startswith(("mapa", "quadro", "tabela"))
        html_tables = len(TABLE_RE.findall(raw))
        if is_annex:
            units.append(
                ContentUnit(
                    fragment_id=fragment_id,
                    role="annex",
                    label=label or "Anexo",
                    source_text_chars=len(cleaned),
                    html_tables=0,
                )
            )
        if is_table:
            units.append(
                ContentUnit(
                    fragment_id=fragment_id,
                    role="table",
                    label=label or "Tabela",
                    source_text_chars=len(cleaned),
                    html_tables=0,
                )
            )
        if html_tables:
            cells, truncated = _table_cells(raw)
            units.append(
                ContentUnit(
                    fragment_id=fragment_id,
                    role="html_table",
                    label=label,
                    source_text_chars=len(cleaned),
                    html_tables=html_tables,
                    table_cells=cells,
                    table_cells_truncated=truncated,
                )
            )
    return units


def probe_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    units = content_units_from_items(items)
    text_chars = 0
    for item in items:
        version = item.get("FragmentoVersao") or {}
        text_chars += len(_clean_text(version.get("Texto") or ""))
    return {
        "articles": len(source_article_ids(items)),
        "text_chars": text_chars,
        "annex_units": sum(1 for unit in units if unit.role == "annex"),
        "table_headings": sum(1 for unit in units if unit.role == "table"),
        "html_tables": sum(unit.html_tables for unit in units if unit.role == "html_table"),
    }


def _table_cells(raw: str) -> tuple[list[str], bool]:
    cells: list[str] = []
    truncated = False
    for block in TABLE_BLOCK_RE.findall(raw):
        for inner in CELL_RE.findall(block):
            text = _clean_text(inner)
            if not text:
                continue
            if len(cells) >= MAX_CELLS:
                truncated = True
                break
            if len(text) > MAX_CELL_CHARS:
                text = text[:MAX_CELL_CHARS]
                truncated = True
            cells.append(text)
        if len(cells) >= MAX_CELLS:
            break
    return cells, truncated


def _is_annex_heading(label: str, fragment: dict[str, Any]) -> bool:
    if label.lower().startswith("anexo"):
        return True
    return bool(fragment.get("IsAnexo")) and label.lower() in {"anexo", ""}


def _article_parts(label: str) -> tuple[str, str | None] | None:
    if ARTICLE_UNICO_RE.match(label.strip()):
        return "unico", None
    match = ARTICLE_RE.match(label.strip())
    if not match:
        return None
    suffix = match.group(2)
    return match.group(1), suffix.upper() if suffix else None


def _division_kind(label: str) -> str | None:
    lowered = label.strip().lower()
    for prefix, kind in DIVISION_KINDS:
        if lowered.startswith(prefix):
            return kind
    if lowered in {"diploma", "assinatura", "preâmbulo", "preambulo"}:
        return lowered.replace("â", "a")
    return None


def _split_numbers(text: str, article_eid: str) -> tuple[str, list[ProvisionNumber], bool]:
    matches = list(NUMBER_RE.finditer(text))
    if len(matches) < 1:
        return text, [], False
    numbers = [match.group(1) for match in matches]
    ints = [int(value) for value in numbers]
    if ints[0] != 1 or ints != list(range(1, len(ints) + 1)):
        return text, [], False
    chapeau = text[: matches[0].start()].strip()
    units: list[ProvisionNumber] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        units.append(
            ProvisionNumber(
                eId=f"{article_eid}__num_{match.group(1)}",
                number=match.group(1),
                text=text[match.end() : end].strip(),
            )
        )
    return chapeau, units, True


def _notes(item: dict[str, Any]) -> list[str]:
    notes: list[str] = []
    for bucket in ("AlteracoesList", "Nota"):
        for entry in ((item.get(bucket) or {}).get("List")) or []:
            if isinstance(entry, str) and entry.strip():
                notes.append(_html_note(entry))
    return notes


def _html_note(value: str) -> str:
    hrefs = HREF_RE.findall(value)
    text = unescape(TAG_RE.sub(" ", value))
    text = text.replace("[L]", " ").replace("[/L]", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if hrefs:
        text = text + " " + " ".join(hrefs)
    return re.sub(r"\s+", " ", text).strip()


def _state(versao_id: Any) -> ProvisionState:
    return STATE_BY_VERSAO.get(str(versao_id), ProvisionState.unknown)


CODE_NAME_RE = re.compile(
    r"^(?:O|A)\s+((?:Código|Estatuto|Regulamento)(?:\s+[A-Za-zÀ-ÿ]+){1,4})",
    re.IGNORECASE,
)


def _approved_title(articles: list[Article]) -> str | None:
    for article in articles:
        if article.body_id != "dec" or article.number not in {"1", "unico"}:
            continue
        blob = article.text
        if article.numbers:
            blob = article.text + "\n" + "\n".join(unit.text for unit in article.numbers)
        match = APPROVAL_RE.search(blob) or CODE_NAME_RE.search(blob)
        if match:
            title = re.sub(r"\s+", " ", match.group(1)).strip(" .")
            return title or None
    return None


def _order(item: dict[str, Any]) -> tuple[float, str]:
    fragment = item.get("ConsolidacaoFragmento") or {}
    try:
        index = float(fragment.get("IndexOrdem") or 0)
    except (TypeError, ValueError):
        index = 0.0
    return index, str(fragment.get("Id") or "")


def _date(value: Any) -> date | None:
    if not value or not isinstance(value, str):
        return None
    head = value.strip()[:10]
    try:
        parsed = date.fromisoformat(head)
    except ValueError:
        return None
    if parsed.year < SENTINEL_YEAR:
        return None
    return parsed


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", unescape(str(value))).strip()


def _clean_text(value: Any) -> str:
    # Strip tags before unescaping. `&lt; 2 MW</td>` would otherwise become
    # `< 2 MW</td>` and the tag pattern would delete the cell text up to the next `>`.
    text = str(value or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = TAG_RE.sub("", text)
    text = unescape(text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip()


_SLUG_PREFIX = (
    r"^(livro|título|titulo|capítulo|capitulo|secção|secao|seção|subsecção|"
    r"divisão|parte|anexo|mapa|quadro|tabela|diploma|assinatura)\s+"
)


def division_eid_base(body_id: str, kind: str, label: str) -> tuple[str, str]:
    """Return the stored label and the stable eId base for one division.

    An empty DRE name is stored as ``kind`` (``outro`` when the fragment is not a
    known division). The slug is taken from that stored label, so the eId cannot
    be ``dec__outro_node`` while the label is ``outro``. A second fragment with
    the same base receives ``__2`` from the caller. The contract check uses this
    same function.
    """
    stored = label.strip() or kind or "outro"
    slug = _slug(stored) or "node"
    return stored, f"{body_id}__{kind}_{slug}"


def _infer_repealed_epigraph(
    state: ProvisionState,
    text: str,
    epigrafe: str | None,
    notes: list[str],
) -> tuple[ProvisionState, list[str]]:
    """DRE sometimes leaves VersaoEstadoId=6 on an article whose only text is the epigraph "(Revogado.)"."""
    if state is not ProvisionState.in_force or text.strip() or not epigrafe:
        return state, notes
    shown = epigrafe.strip()
    if not _REVOKED_EPIGRAPH.match(shown):
        return state, notes
    return ProvisionState.repealed, [*notes, REPEAL_INFERRED_NOTE.format(epigraph=shown)]


def _slug(label: str) -> str:
    token = unicodedata.normalize("NFKD", label.strip())
    token = "".join(ch for ch in token if not unicodedata.combining(ch))
    token = re.sub(_SLUG_PREFIX, "", token, flags=re.IGNORECASE)
    token = token.replace("º", "").replace(".", "")
    token = re.sub(r"\s+", "_", token)
    token = re.sub(r"[^0-9A-Za-z_-]", "", token)
    return token[:40]


def _str_or_none(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value)
