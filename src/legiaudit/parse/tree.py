"""Article tree for one normalised act.

Division, article and n.º eIds are the ones the normaliser already stored.
Those division ids are the ``division_eid_base`` form (``body__kind_slug``,
with ``__2`` when the same base is reused). Alíneas and subalíneas are split
out of the article or n.º text and named ``{parent}__al_{letter}`` and
``{parent}__sub_{roman}``.

The Akoma Ntoso name is recorded beside the Portuguese kind. The eId itself
stays in the normaliser's shape so it matches the contract check.
"""

from __future__ import annotations

import re
from typing import Any

from legiaudit.normalize.dre_tree import division_eid_base

AKN_NAME = {
    "parte": "part",
    "livro": "book",
    "titulo": "title",
    "capitulo": "chapter",
    "seccao": "section",
    "subseccao": "subsection",
    "divisao": "division",
    "anexo": "attachment",
    "mapa": "hcontainer",
    "quadro": "hcontainer",
    "tabela": "hcontainer",
    "diploma": "preface",
    "assinatura": "signature",
    "preambulo": "preamble",
    "outro": "hcontainer",
    "artigo": "article",
    "numero": "paragraph",
    "alinea": "point",
    "subalinea": "indent",
}

_LINE_MARK = re.compile(r"^([a-z]|i{1,3}|iv|vi{0,3}|ix|x)\)\s*(.*)$")
_ROMAN_VALUE = {
    "i": 1,
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
    "viii": 8,
    "ix": 9,
    "x": 10,
}


def article_tree(act: Any) -> dict[str, Any]:
    """Flat tree: each node points at ``parent_eId``. Document order is preorder."""
    divisions, articles = _parts(act)
    nodes: list[dict[str, Any]] = []
    mismatches = 0
    for division in divisions:
        kind = str(division.get("kind") or "outro")
        label = str(division.get("label") or "")
        body_id = str(division.get("body_id") or "")
        eid = str(division.get("eId") or "")
        _stored, base = division_eid_base(body_id, kind, label)
        if eid != base and not eid.startswith(base + "__"):
            mismatches += 1
        nodes.append(
            _node(
                eid=eid,
                parent=division.get("parent_eId"),
                kind=kind,
                label=label,
                body_id=body_id,
                state=str(division.get("state") or "unknown"),
                text_chars=len(division.get("text") or ""),
                sort=_fragment_sort(division.get("source_fragment_id"), eid),
            )
        )
    for article in articles:
        eid = str(article.get("eId") or "")
        body_id = str(article.get("body_id") or "")
        state = str(article.get("state") or "unknown")
        label = str(article.get("label") or "")
        nodes.append(
            _node(
                eid=eid,
                parent=article.get("parent_eId"),
                kind="artigo",
                label=label,
                body_id=body_id,
                number=article.get("number"),
                suffix=article.get("suffix"),
                state=state,
                text_chars=len(article.get("text") or ""),
                sort=_fragment_sort(article.get("source_fragment_id"), eid),
            )
        )
        if article.get("numbers_split"):
            for number in article.get("numbers") or []:
                number_eid = str(number.get("eId") or "")
                nodes.append(
                    _node(
                        eid=number_eid,
                        parent=eid,
                        kind="numero",
                        label=f"n.º {number.get('number')}",
                        body_id=body_id,
                        number=str(number.get("number") or ""),
                        state=state,
                        text_chars=len(number.get("text") or ""),
                        sort=(0, int(number["number"]) if str(number.get("number") or "").isdigit() else 0, number_eid),
                    )
                )
                nodes.extend(_alineas(number.get("text") or "", number_eid, body_id, state))
        nodes.extend(_alineas(article.get("text") or "", eid, body_id, state))
    ordered = _preorder(nodes)
    return {
        "canonical_id": _canonical(act),
        "nodes": ordered,
        "node_count": len(ordered),
        "alinea_count": sum(1 for node in ordered if node["kind"] == "alinea"),
        "subalinea_count": sum(1 for node in ordered if node["kind"] == "subalinea"),
        "division_eid_mismatches": mismatches,
    }


def _parts(act: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if isinstance(act, dict):
        return list(act.get("divisions") or []), list(act.get("articles") or [])
    divisions = [item.model_dump(mode="json") for item in act.divisions]
    articles = [item.model_dump(mode="json") for item in act.articles]
    return divisions, articles


def _canonical(act: Any) -> str:
    if isinstance(act, dict):
        return str(act.get("canonical_id") or "")
    return str(act.canonical_id)


def _node(
    *,
    eid: str,
    parent: Any,
    kind: str,
    label: str,
    body_id: str,
    state: str,
    text_chars: int,
    sort: tuple,
    number: str | None = None,
    suffix: str | None = None,
    text: str | None = None,
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "eId": eid,
        "parent_eId": parent or None,
        "kind": kind,
        "akn": AKN_NAME.get(kind, "hcontainer"),
        "label": label,
        "body_id": body_id,
        "number": number,
        "suffix": suffix,
        "state": state,
        "text_chars": text_chars,
        "_sort": sort,
    }
    if text is not None:
        node["text"] = text
    return node


def _fragment_sort(fragment_id: Any, eid: str) -> tuple:
    raw = str(fragment_id or "")
    if raw.isdigit():
        return (0, int(raw), eid)
    return (1, raw, eid)


def _alineas(text: str, parent_eid: str, body_id: str, state: str) -> list[dict[str, Any]]:
    parsed = _parse_alinea_block(text)
    nodes: list[dict[str, Any]] = []
    used = {parent_eid}
    for index, item in enumerate(parsed):
        eid = _fresh(used, f"{parent_eid}__al_{item['letter']}")
        nodes.append(
            _node(
                eid=eid,
                parent=parent_eid,
                kind="alinea",
                label=f"{item['letter']})",
                body_id=body_id,
                number=item["letter"],
                state=state,
                text_chars=len(item["text"]),
                text=item["text"],
                sort=(0, index, eid),
            )
        )
        for sub_index, sub in enumerate(item["subs"]):
            sub_eid = _fresh(used, f"{eid}__sub_{sub['token']}")
            nodes.append(
                _node(
                    eid=sub_eid,
                    parent=eid,
                    kind="subalinea",
                    label=f"{sub['token']})",
                    body_id=body_id,
                    number=sub["token"],
                    state=state,
                    text_chars=len(sub["text"]),
                    text=sub["text"],
                    sort=(0, sub_index, sub_eid),
                )
            )
    return nodes


def _fresh(used: set[str], base: str) -> str:
    eid = base
    n = 2
    while eid in used:
        eid = f"{base}__{n}"
        n += 1
    used.add(eid)
    return eid


def _parse_alinea_block(text: str) -> list[dict[str, Any]]:
    if not text:
        return []
    lines = text.split("\n")
    if len(lines) == 1 and ";" in text:
        inline = _parse_inline(text)
        if inline:
            return inline
    return _parse_lines(lines)


def _parse_lines(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    current_sub: dict[str, Any] | None = None
    started = False
    expected = "a"
    next_roman = 1
    for line in lines:
        mark = _LINE_MARK.match(line.strip())
        token = mark.group(1).lower() if mark else ""
        rest = mark.group(2).strip() if mark else ""
        if mark and not started and token == "a" and token not in _ROMAN_VALUE:
            started = True
        is_next_letter = (
            token == expected and len(token) == 1 and not _prefer_roman(token, expected, next_roman, current)
        )
        if started and mark and is_next_letter:
            current = {"letter": token, "parts": [rest] if rest else [], "subs": []}
            items.append(current)
            current_sub = None
            expected = chr(ord(expected) + 1)
            next_roman = 1
            continue
        if started and current is not None and mark and token in _ROMAN_VALUE and _ROMAN_VALUE[token] == next_roman:
            current_sub = {"token": token, "parts": [rest] if rest else []}
            current["subs"].append(current_sub)
            next_roman += 1
            continue
        if started and current is not None:
            # A later marker that is not the next alínea or subalínea means this
            # block is not a clean list. Drop it rather than invent structure.
            if mark:
                return []
            target = current_sub if current_sub is not None else current
            if line.strip():
                target["parts"].append(line.strip())
            continue
    if not items:
        return []
    return [_finish_item(item) for item in items]


def _prefer_roman(token: str, expected: str, next_roman: int, current: dict[str, Any] | None) -> bool:
    """``i)`` continues subalíneas unless the alínea sequence itself expects ``i``."""
    if token not in _ROMAN_VALUE or current is None:
        return False
    if token == expected:
        return False
    return _ROMAN_VALUE[token] == next_roman


def _parse_inline(text: str) -> list[dict[str, Any]]:
    pieces = re.split(r";\s*(?=[a-z]\))", text)
    if len(pieces) < 2:
        return []
    items: list[dict[str, Any]] = []
    expected = "a"
    for index, piece in enumerate(pieces):
        match = re.search(r"([a-z])\)\s*(.*)$", piece, re.DOTALL)
        if not match:
            return []
        letter = match.group(1)
        if letter != expected:
            return []
        # The first piece may have a chapeau before ``a)``. A citation such as
        # "alíneas a) e b)" has no semicolon and does not reach this splitter.
        body = match.group(2).strip()
        if index == 0 and re.search(r"\bartigo\b|\bn\.º\b", piece[: match.start()], re.IGNORECASE):
            return []
        items.append({"letter": letter, "parts": [body] if body else [], "subs": []})
        expected = chr(ord(expected) + 1)
    return [_finish_item(item) for item in items]


def _finish_item(item: dict[str, Any]) -> dict[str, Any]:
    subs = [{"token": sub["token"], "text": " ".join(sub["parts"]).strip()} for sub in item["subs"]]
    return {"letter": item["letter"], "text": " ".join(item["parts"]).strip(), "subs": subs}


def _preorder(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    children: dict[str | None, list[dict[str, Any]]] = {}
    for node in nodes:
        children.setdefault(node.get("parent_eId"), []).append(node)
    for kids in children.values():
        kids.sort(key=lambda item: item["_sort"])
    ordered: list[dict[str, Any]] = []

    def walk(parent: str | None) -> None:
        for node in children.get(parent, []):
            clean = {key: value for key, value in node.items() if key != "_sort"}
            ordered.append(clean)
            walk(node["eId"])

    walk(None)
    # A parent id that is not itself a node (should not happen) is still emitted.
    seen = {node["eId"] for node in ordered}
    for node in nodes:
        if node["eId"] not in seen:
            ordered.append({key: value for key, value in node.items() if key != "_sort"})
    return ordered
