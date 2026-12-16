"""Independent second annotation of the blind citation cases.

Reads only benchmark/recheck/blind_input.jsonl and the normalised acts.
Does not read citations.jsonl expected fields or the citation parser.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict

from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_json

PROVENANCE = "AI-annotated (Grok 4.6), independent blind recheck"
EMPTY = {
    "article": None,
    "suffix": None,
    "number": None,
    "alinea": None,
    "subalinea": None,
    "article_end": None,
    "number_end": None,
    "alinea_end": None,
}
NON_PROVISION_RAW = (
    "diario da republica",
    "boletim do trabalho e emprego",
    "artigo matricial",
    "artigo da matriz",
)
NAMED_IN_CORPUS = {
    "código dos contratos públicos": "eli/dec-lei/18/2008/p",
    "código do procedimento administrativo": "eli/dec-lei/4/2015/p",
    "código de processo civil": "eli/lei/41/2013/p",
    "código de processo penal": "eli/dec-lei/78/1987/p",
    "código do trabalho": "eli/lei/7/2009/p",
    "código civil": "eli/dec-lei/47344/1966/p",
    "código penal": "eli/dec-lei/48/1995/p",
    "código das sociedades comerciais": "eli/dec-lei/262/1986/p",
    "código do notariado": "eli/dec-lei/207/1995/p",
    "código do registo predial": "eli/dec-lei/224/1984/p",
    "estatuto dos benefícios fiscais": "eli/dec-lei/215/1989/p",
    "lei geral tributária": "eli/dec-lei/398/1998/p",
    "regulamento de sinalização do trânsito": "eli/decregul/22-a/1998/p",
    "estatuto das estradas da rede rodoviária nacional": "eli/lei/34/2015/p",
    "estatuto das estradas": "eli/lei/34/2015/p",
    "constituição da república portuguesa": "pt:decreto-aprovacao-constituicao:unknown:1976:dr34520775",
    "constituição da república": "pt:decreto-aprovacao-constituicao:unknown:1976:dr34520775",
    "constituição": "pt:decreto-aprovacao-constituicao:unknown:1976:dr34520775",
    "novo código civil": "eli/dec-lei/47344/1966/p",
    "novo código": "eli/dec-lei/47344/1966/p",
}
TYPE_SLUGS = (
    ("decreto legislativo regional", "decreto-legislativo-regional"),
    ("decreto regulamentar regional", "decreto-regulamentar-regional"),
    ("decreto regulamentar", "decreto-regulamentar"),
    ("decreto-lei", "decreto-lei"),
    ("lei orgânica", "lei-organica"),
    ("lei organica", "lei-organica"),
    ("portaria", "portaria"),
    ("lei", "lei"),
    ("decreto", "decreto"),
)
ART_RE = re.compile(r"(\d+)\.º(?:-([A-Z]))?", re.I)
NUM_TOKEN = re.compile(r"(\d+)")
ALINEA_TOKEN = re.compile(r"([a-z])\)")
ACT_NUM_RE = re.compile(
    r"(Decreto Legislativo Regional|Decreto Regulamentar Regional|Decreto Regulamentar|"
    r"Decreto-Lei|Lei Orgânica|Lei|Portaria|Decreto)\s+n\.º\s+"
    r"(\d+(?:-[A-Z])?/\d{2,4}(?:/[A-Z0-9])?|\d{4,6})"
    r"(?:,\s*de\s+\d{1,2}\s+de\s+[A-Za-zÀ-ÿ]+)?",
    re.I,
)
EU_DIR_RE = re.compile(
    r"(?:Directiva|Diretiva)\s+(?:n\.º\s+)?(\d+)\s*/\s*(\d+)\s*/\s*(CEE|CE|UE)",
    re.I,
)
EU_REG_RE = re.compile(
    r"Regulamento\s*\(\s*(CE|CEE|UE|EU)\s*\)\s*(?:n\.º\s+)?(\d+)\s*/\s*(\d+)",
    re.I,
)
NAMED_TITLE_RE = re.compile(
    r"(Código(?:\s+(?:do|da|de|dos|das)\s+[A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+){0,6})|"
    r"Estatuto(?:\s+(?:do|da|de|dos|das)\s+[A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+){0,6})|"
    r"Regime(?:\s+[A-Za-zÀ-ÿ]+){1,10}|"
    r"Constitui[cç][aã]o(?:\s+da\s+Rep[uú]blica(?:\s+Portuguesa)?)?)",
    re.I,
)
DATE_TAIL_RE = re.compile(r",\s*de\s+\d{1,2}\s+de\s+[A-Za-zÀ-ÿ]+", re.I)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text.replace("º", "").lower()).strip()


def sel(**kwargs) -> dict:
    row = dict(EMPTY)
    row.update(kwargs)
    return row


def load_acts() -> dict:
    acts = {}
    for path in (data_dir() / "normalized" / "acts").glob("*.json.zst"):
        act = decompress_json(path.read_bytes())
        acts[act["canonical_id"]] = act
    return acts


def corpus_numbers(acts: dict) -> dict[str, list[str]]:
    by_number: dict[str, list[str]] = defaultdict(list)
    for act in acts.values():
        raw = (act.get("number") or "").strip()
        if not raw:
            continue
        by_number[fold(raw)].append(act["canonical_id"])
        expanded = expand_number(raw)
        if expanded != raw:
            by_number[fold(expanded)].append(act["canonical_id"])
        collapsed = collapse_number(raw)
        if collapsed != raw:
            by_number[fold(collapsed)].append(act["canonical_id"])
    return by_number


def expand_number(number: str) -> str:
    parts = number.split("/")
    if len(parts) >= 2 and re.fullmatch(r"\d{2}", parts[1]):
        year = int(parts[1])
        parts[1] = str(2000 + year if year <= 26 else 1900 + year)
        return "/".join(parts)
    return number


def collapse_number(number: str) -> str:
    parts = number.split("/")
    if len(parts) >= 2 and re.fullmatch(r"\d{4}", parts[1]):
        parts[1] = parts[1][2:]
        return "/".join(parts)
    return number


def in_guillemets(text: str, start: int) -> bool:
    depth = 0
    for char in text[:start]:
        if char == "«":
            depth += 1
        elif char == "»":
            depth = max(0, depth - 1)
    return depth > 0


def sentence_around(text: str, start: int, end: int) -> str:
    left = text.rfind("\n", 0, start)
    right = text.find("\n", end)
    chunk = text[(left + 1 if left >= 0 else 0) : (right if right >= 0 else len(text))]
    return chunk


def article_index(act: dict) -> dict[tuple[str | None, str | None], list[dict]]:
    index: dict[tuple[str | None, str | None], list[dict]] = defaultdict(list)
    for article in act["articles"]:
        index[(article["number"], article.get("suffix") or None)].append(article)
    return index


def same_body_order(act: dict, body_id: str) -> list[dict]:
    return [article for article in act["articles"] if article["body_id"] == body_id]


def parse_articles(phrase: str) -> list[tuple[str, str | None]]:
    return [(match.group(1), (match.group(2) or "").upper() or None) for match in ART_RE.finditer(phrase)]


def split_list_or_range(phrase: str, items: list) -> tuple[str, list]:
    folded = fold(phrase)
    if re.search(r"\ba\b", folded) and len(items) == 2 and "," not in phrase and not re.search(r"\be\b", folded):
        return "range", items
    return "list", items


def parse_alineas(phrase: str) -> list[str]:
    return [match.group(1) for match in ALINEA_TOKEN.finditer(phrase)]


def parse_numbers(phrase: str) -> list[str]:
    return [match.group(1) for match in NUM_TOKEN.finditer(phrase)]


def provision_selectors(phrase: str) -> list[dict]:
    phrase = phrase.strip().rstrip(".,;")
    if not phrase:
        return []
    alinea_m = re.search(r"alíneas?\s+(.+?)(?:\s+d[oa]s?\s+|\s*$)", phrase, re.I)
    number_m = re.search(
        r"(?:n\.ºs|n\.os|n\.º|números?)\s+(.+?)(?:\s+d[oa]s?\s+|\s*$)",
        phrase,
        re.I,
    )
    article_m = re.search(r"artigos?\s+(.+)$", phrase, re.I)
    articles = parse_articles(article_m.group(1) if article_m else "")
    alineas = parse_alineas(alinea_m.group(1) if alinea_m else "")
    # n.º tokens after stripping article numbers already captured
    number_phrase = number_m.group(1) if number_m else ""
    if article_m and number_m and number_m.start() > article_m.start():
        # "artigo 326.º, n.º 1"
        numbers = parse_numbers(number_phrase)
    elif number_m:
        numbers = parse_numbers(re.split(r"d[oa]s?\s+artigo", number_phrase, flags=re.I)[0])
    else:
        numbers = []
    if not articles and not numbers and not alineas:
        return []
    art_mode, art_items = split_list_or_range(article_m.group(1) if article_m else "", articles)
    num_mode, num_items = split_list_or_range(number_phrase, numbers)
    ali_mode, ali_items = split_list_or_range(alinea_m.group(1) if alinea_m else "", alineas)

    def attach(base: dict) -> list[dict]:
        rows = [dict(base)]
        if ali_items:
            if ali_mode == "range" and len(ali_items) == 2:
                rows[0]["alinea"] = ali_items[0]
                rows[0]["alinea_end"] = ali_items[1]
            elif len(ali_items) > 1:
                rows = [sel(**{**base, "alinea": item}) for item in ali_items]
            else:
                rows[0]["alinea"] = ali_items[0]
        if num_items and not base.get("number"):
            extra = []
            for row in rows:
                if num_mode == "range" and len(num_items) == 2:
                    extra.append(sel(**{**row, "number": num_items[0], "number_end": num_items[1]}))
                elif len(num_items) > 1:
                    extra.extend(sel(**{**row, "number": item}) for item in num_items)
                else:
                    extra.append(sel(**{**row, "number": num_items[0]}))
            rows = extra
        return rows

    if art_mode == "range" and len(art_items) == 2:
        base = sel(
            article=art_items[0][0],
            suffix=art_items[0][1],
            article_end=art_items[1][0],
        )
        if art_items[1][1]:
            # range into a lettered article: keep end number, suffix of the end is not a schema field
            pass
        return attach(base)
    if art_items:
        out = []
        for article, suffix in art_items:
            out.extend(attach(sel(article=article, suffix=suffix)))
        return out
    return attach(sel())


def _named_hit(text: str) -> tuple[str, dict] | None:
    folded = fold(text)
    for name, canonical in sorted(NAMED_IN_CORPUS.items(), key=lambda item: -len(item[0])):
        if fold(name) in folded:
            return "named", {"title": name, "canonical": canonical}
    match = NAMED_TITLE_RE.search(text)
    if match:
        title = re.sub(r"\s+", " ", match.group(1)).strip().rstrip(".,;:")
        key = fold(title)
        for name, canonical in NAMED_IN_CORPUS.items():
            if fold(name) == key or key.startswith(fold(name)):
                return "named", {"title": name, "canonical": canonical}
        if len(title) > 8:
            return "named_external", {"title": title}
    return None


def extract_act(span: str, after: str, before: str) -> tuple[str | None, dict]:
    nearby = span + " " + after[:200]
    eu = EU_DIR_RE.search(nearby)
    if eu:
        return "eu", {"kind": "dir", "a": eu.group(1), "b": eu.group(2), "series": eu.group(3).upper()}
    eu = EU_REG_RE.search(nearby)
    if eu:
        return "eu", {"kind": "reg", "n": eu.group(2), "year": eu.group(3), "series": eu.group(1).upper()}
    if "mesmo regulamento" in fold(after[:90]):
        eu = EU_REG_RE.search(before[-500:])
        if eu:
            return "eu", {"kind": "reg", "n": eu.group(2), "year": eu.group(3), "series": eu.group(1).upper()}
    named_in_span = _named_hit(span)
    if named_in_span and not re.match(r"\s*,?\s*aprovado pel[oa]\s+", after, re.I):
        return named_in_span
    if re.match(r"\s*,?\s*aprovado pel[oa]\s+", after, re.I):
        numbered = ACT_NUM_RE.search(after[:200])
        if numbered:
            return "numbered", {"type": numbered.group(1), "number": numbered.group(2).replace(" ", "")}
    in_span = ACT_NUM_RE.search(span)
    attached = re.match(
        r"\s*(?:,\s*de\s+\d{1,2}\s+de\s+[A-Za-zÀ-ÿ]+)?\s*d[oa]s?\s+"
        r"(Decreto Legislativo Regional|Decreto Regulamentar Regional|Decreto Regulamentar|"
        r"Decreto-Lei|Lei Orgânica|Lei|Portaria|Decreto)\s+n\.º",
        after,
        re.I,
    )
    after_act = ACT_NUM_RE.search(after[:180]) if attached or in_span else None
    chosen = in_span or after_act
    if chosen:
        return "numbered", {"type": chosen.group(1), "number": chosen.group(2).replace(" ", "")}
    attached_named = re.match(r"\s*d[oa]s?\s+(Código|Estatuto|Regime|Constitui)", after, re.I)
    named = named_in_span or (_named_hit(after[:180]) if attached_named else None)
    if named:
        return named
    if "daquele diploma" in fold(after[:90]):
        numbered = ACT_NUM_RE.search(before[-500:])
        if numbered:
            return "numbered", {"type": numbered.group(1), "number": numbered.group(2)}
        named = _named_hit(before[-500:])
        if named:
            return named
    return None, {}


def provision_phrase(span: str) -> str:
    text = EU_DIR_RE.sub("", span)
    text = EU_REG_RE.sub("", text)
    text = ACT_NUM_RE.sub("", text)
    text = DATE_TAIL_RE.sub("", text)
    text = re.sub(r"\bd[oa]s?\s+(Código|Estatuto|Regime|Constitui[cç][aã]o)\b.*", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip(" ,;.-")


def relative_kind(span: str) -> str | None:
    folded = fold(span)
    mapping = (
        ("artigos anteriores", None),
        ("artigo anterior", "previous_article"),
        ("artigo seguinte", "next_article"),
        ("presente artigo", "this_article"),
        ("deste artigo", "this_article"),
        ("neste artigo", "this_article"),
        ("numeros anteriores", "previous_numbers"),
        ("n.os anteriores", "previous_numbers"),
        ("n.s anteriores", "previous_numbers"),
        ("numero anterior", "previous_number"),
        ("n.o anterior", "previous_number"),
        ("numero seguinte", "next_number"),
        ("n.o seguinte", "next_number"),
        ("presente diploma", "this_act"),
        ("presente codigo", "this_act"),
        ("presente lei", "this_act"),
        ("presente decreto", "this_act"),
        ("da presente lei", "this_act"),
        ("deste codigo", "this_act"),
    )
    for needle, kind in mapping:
        if needle in folded:
            return kind
    return None


def slug_type(label: str) -> str:
    folded = fold(label)
    for needle, slug in TYPE_SLUGS:
        if folded.startswith(needle) or folded == needle:
            return slug
    return fold(label).replace(" ", "-")


def region_of(number: str) -> tuple[str, str]:
    upper = number.upper()
    if upper.endswith("/A"):
        return number[:-2], "a"
    if upper.endswith("/M"):
        return number[:-2], "m"
    return number, "p"


def resolve_numbered(info: dict, numbers: dict[str, list[str]]) -> str:
    raw = info["number"]
    slug = slug_type(info["type"])
    stripped, region = region_of(raw)
    keys = [fold(raw), fold(expand_number(raw)), fold(collapse_number(raw)), fold(stripped), fold(expand_number(stripped))]
    hits: list[str] = []
    for key in keys:
        for canonical in numbers.get(key, []):
            if canonical not in hits:
                hits.append(canonical)
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return "ambiguous"
    return f"external:{slug}/{stripped}/{region}"


def eu_id(info: dict) -> str:
    if info["kind"] == "dir":
        return f"eu:dir/{info['a']}/{info['b']}/{info['series']}"
    return f"eu:reg/{info['n']}/{info['year']}"


def lookup_provision(act: dict, selectors: list[dict], preferred_body: str | None) -> tuple[str | None, list[dict], str | None]:
    if not selectors or all(item["article"] is None and item["number"] is None for item in selectors):
        return None, [], None
    index = article_index(act)
    bodies_hit: list[str] = []
    states: list[str] = []
    matched: list[dict] = []
    missing = False
    for selector in selectors:
        if selector["article"] is None:
            continue
        hits = index.get((selector["article"], selector["suffix"]), [])
        if selector.get("article_end"):
            # range: require start article; status from start
            if not hits:
                missing = True
                continue
        if not hits:
            missing = True
            continue
        chosen = None
        if preferred_body and any(item["body_id"] == preferred_body for item in hits):
            chosen = next(item for item in hits if item["body_id"] == preferred_body)
        elif len({item["body_id"] for item in hits}) == 1:
            chosen = hits[0]
        else:
            bodies_hit.extend(item["body_id"] for item in hits)
            matched.extend(hits)
            continue
        bodies_hit.append(chosen["body_id"])
        states.append(chosen["state"])
        matched.append(chosen)
        if selector["number"] and chosen.get("numbers"):
            nums = {item["number"] for item in chosen["numbers"]}
            if chosen.get("numbers_split") and selector["number"] not in nums:
                if selector.get("number_end"):
                    if not any(selector["number"] <= item <= (selector["number_end"] or "") for item in nums):
                        missing = True
                else:
                    missing = True
    unique_bodies = list(dict.fromkeys(bodies_hit))
    if missing and not matched:
        return None, [], "missing"
    if not matched and unique_bodies:
        return None, [], "ambiguous"
    if len(unique_bodies) > 1 and not (preferred_body and preferred_body in unique_bodies):
        unique_each = True
        for selector in selectors:
            if selector["article"] is None:
                continue
            if len(index.get((selector["article"], selector["suffix"]), [])) != 1:
                unique_each = False
                break
        if unique_each:
            if any(state in {"repealed", "suspended"} for state in states):
                return None, matched, "repealed"
            return None, matched, "resolved"
        return None, matched, "ambiguous"
    body = preferred_body if preferred_body in unique_bodies else (unique_bodies[0] if unique_bodies else None)
    if any(state in {"repealed", "suspended"} for state in states):
        return body, matched, "repealed"
    if states and all(state == "in_force" for state in states):
        return body, matched, "resolved"
    if matched:
        return body, matched, "resolved"
    return body, matched, "missing"


def historical_reason(sentence: str, span: str) -> str | None:
    folded = fold(sentence)
    span_f = fold(span)
    if any(
        token in folded
        for token in (
            "consideram-se feitas",
            "consideram-se efectuadas",
            "consideram-se efetuadas",
            "entendem-se feitas",
        )
    ):
        # A "sem prejuízo" pointer in the same sentence is a live exception, not the redirected reference.
        if "sem prejuizo" in folded:
            tail = folded.split("sem prejuizo", 1)[-1]
            if span_f in tail:
                return None
        return "redirect"
    if "transitoriamente" in folded:
        return "transitional"
    if "mantem-se em vigor" in folded:
        after_keep = folded.split("mantem-se em vigor", 1)[-1][:160]
        if span_f in after_keep:
            return "transitional"
        if re.search(r"ate a (publicacao|aprovacao)", folded) and span_f in folded:
            return "transitional"
    if re.search(r"(sao|e|fica|ficam)\s+revogad", folded):
        return "repeal"
    return None


def tag_for(row: dict) -> str:
    span = fold(row["span"])
    if not row["is_citation"]:
        return "non_provision"
    structure = row["structure"]
    status = row["status"]
    sentence = fold(row["_sentence"])
    if row["_quoted"]:
        return "quoted_amending"
    if structure and structure["relative"] in {
        "previous_article",
        "next_article",
        "this_article",
        "previous_number",
        "next_number",
        "previous_numbers",
        "this_act",
    }:
        rel = structure["relative"]
        if any(
            token in sentence
            for token in (
                "consideram-se feitas",
                "consideram-se efectuadas",
                "consideram-se efetuadas",
                "entendem-se feitas",
            )
        ):
            return "reference_redirection"
        if rel != "this_act":
            return "internal_relative"
    if status == "historical" and ("consideram-se" in sentence or "entendem-se" in sentence):
        return "reference_redirection"
    if status == "historical" and re.search(r"revogad", sentence):
        return "repealing_clause"
    if status == "historical" and ("mantem-se em vigor" in sentence or "transitoriamente" in sentence):
        return "transitional_saving"
    if structure and str(structure["target_act"]).startswith("eu:"):
        return "eu_act"
    if "/a" in span or "/m" in span or str(structure["target_act"]).endswith("/a") or str(structure["target_act"]).endswith("/m"):
        return "regional_series"
    if row["_regional_application"]:
        return "regional_application"
    if status == "repealed":
        return "repealed_target"
    selectors = (structure or {}).get("selectors") or []
    if any(item.get("suffix") for item in selectors):
        return "lettered_article"
    if any(item.get("alinea") and item.get("number") and item.get("article") for item in selectors):
        return "nested"
    if any(item.get("alinea") for item in selectors):
        return "alinea"
    if len(selectors) > 1 or any(item.get("article_end") or item.get("number_end") or item.get("alinea_end") for item in selectors):
        return "range_or_list"
    target = (structure or {}).get("target_act") or ""
    if target.startswith("external:"):
        return "external_numbered"
    if target.startswith("named:"):
        return "external_named"
    if target not in {"this", "ambiguous"} and target in NAMED_IN_CORPUS.values():
        if fold(row["span"]) in NAMED_IN_CORPUS or any(name in fold(row["span"]) for name in NAMED_IN_CORPUS):
            return "code_by_name"
    if row["_approving"]:
        return "approving_vs_annex"
    if status == "ambiguous":
        return "ambiguous"
    if re.search(r"\b20(24|25|26)\b", sentence) and row["act_id"] in {"eli/lei/45-a/2024/p", "eli/declegreg/6/2024/m"}:
        return "spent_provision"
    if target == "this":
        return "internal_article"
    return "internal_article"


def annotate(row: dict, acts: dict, numbers: dict[str, list[str]]) -> dict:
    span = row["span"]
    folded = fold(span)
    act = acts[row["act_id"]]
    unit = row["unit_text"]
    start, end = row["span_start"], row["span_end"]
    after = unit[end:]
    before = unit[:start]
    sentence = unit[max(0, start - 280) : min(len(unit), end + 200)]
    quoted = in_guillemets(unit, start)
    unsure = None
    speaker_body = row["speaker_body_id"]
    source_article = row["source_article"]
    source_suffix = row["source_suffix"]

    if folded in NON_PROVISION_RAW or re.fullmatch(r"en\d+[a-z]?", folded) or re.fullmatch(r"ic\d+[a-z]?", folded):
        return finish(
            row,
            is_citation=False,
            status=None,
            structure=None,
            tag="non_provision",
            unsure=None,
            sentence=sentence,
            quoted=False,
            approving=False,
            regional_application=False,
        )

    rel = relative_kind(span)
    act_kind, act_info = extract_act(span, after, before)
    selectors = (
        []
        if rel
        in {
            "this_act",
            "previous_article",
            "next_article",
            "this_article",
            "previous_number",
            "next_number",
            "previous_numbers",
        }
        else provision_selectors(provision_phrase(span))
    )

    target_act = "this"
    numbering_body: str | None = speaker_body
    status = "resolved"

    if rel == "this_act":
        selectors = []
        numbering_body = None
        target_act = "this"
    elif rel == "this_article":
        selectors = [sel(article=source_article, suffix=source_suffix)]
        numbering_body = speaker_body
        target_act = "this"
    elif rel == "previous_article":
        order = same_body_order(act, speaker_body)
        index = next(i for i, item in enumerate(order) if item["eId"] == row["source_eid"])
        if index == 0:
            status = "missing"
            selectors = []
            unsure = "artigo anterior at the start of the numbering body"
        else:
            prev = order[index - 1]
            selectors = [sel(article=prev["number"], suffix=prev.get("suffix"))]
            numbering_body = speaker_body
            status = "repealed" if prev["state"] in {"repealed", "suspended"} else "resolved"
        target_act = "this"
    elif rel == "next_article":
        order = same_body_order(act, speaker_body)
        index = next(i for i, item in enumerate(order) if item["eId"] == row["source_eid"])
        if index + 1 >= len(order):
            status = "missing"
            selectors = []
            unsure = "artigo seguinte at the end of the numbering body"
        else:
            nxt = order[index + 1]
            selectors = [sel(article=nxt["number"], suffix=nxt.get("suffix"))]
            numbering_body = speaker_body
            status = "repealed" if nxt["state"] in {"repealed", "suspended"} else "resolved"
        target_act = "this"
    elif rel in {"previous_number", "next_number", "previous_numbers"}:
        article = next(item for item in act["articles"] if item["eId"] == row["source_eid"])
        nums = [item["number"] for item in article.get("numbers") or []]
        src = row["source_number"]
        numbering_body = speaker_body
        target_act = "this"
        if not article.get("numbers_split") or src is None or (src == "1" and len(nums) <= 1 and rel != "this_article"):
            # Neighbour cannot be read from the split n.ºs.
            if not article.get("numbers_split") and src is None:
                # Unsplit article text: resolve from the local 'N -' heading before the span.
                current = None
                prefix = unit[:start]
                found = [match.group(1) for match in re.finditer(r"(?:^|\n)(\d+)\s*[-–.]", prefix)]
                current = found[-1] if found else None
                if rel == "previous_number" and current and current.isdigit() and int(current) > 1:
                    selectors = [sel(article=source_article, suffix=source_suffix, number=str(int(current) - 1))]
                    status = "resolved"
                elif rel == "next_number" and current:
                    selectors = [sel(article=source_article, suffix=source_suffix, number=str(int(current) + 1))]
                    status = "resolved"
                else:
                    selectors = [sel(article=source_article, suffix=source_suffix)]
                    status = "unverifiable_structure"
                    unsure = "n.º neighbour in an unsplit article"
            else:
                selectors = [sel(article=source_article, suffix=source_suffix)]
                status = "ambiguous"
                unsure = "n.º neighbour cannot be read from the split article tree"
        else:
            pos = nums.index(src) if src in nums else -1
            if rel == "previous_number":
                if pos > 0:
                    selectors = [sel(article=source_article, suffix=source_suffix, number=nums[pos - 1])]
                    status = "resolved"
                else:
                    selectors = [sel(article=source_article, suffix=source_suffix)]
                    status = "missing"
            elif rel == "next_number":
                if 0 <= pos < len(nums) - 1:
                    selectors = [sel(article=source_article, suffix=source_suffix, number=nums[pos + 1])]
                    status = "resolved"
                else:
                    selectors = [sel(article=source_article, suffix=source_suffix)]
                    status = "missing"
            else:
                if pos > 0:
                    selectors = [
                        sel(article=source_article, suffix=source_suffix, number=nums[0], number_end=nums[pos - 1])
                        if pos > 1
                        else sel(article=source_article, suffix=source_suffix, number=nums[0])
                    ]
                    if pos > 1 and pos != 2:
                        # list of previous numbers rather than a closed range of two
                        selectors = [sel(article=source_article, suffix=source_suffix, number=item) for item in nums[:pos]]
                    status = "resolved"
                else:
                    selectors = [sel(article=source_article, suffix=source_suffix)]
                    status = "missing"

    approving = False
    regional_application = row["act_id"] == "eli/declegreg/35/2006/m" and act_kind == "numbered"

    if rel is None:
        if act_kind == "eu":
            target_act = eu_id(act_info)
            numbering_body = None if not selectors or all(item["article"] is None for item in selectors) else "eu"
            # EU article numbering is outside the corpus
            numbering_body = None
            status = "eu"
        elif act_kind == "named":
            target_act = act_info["canonical"]
            numbering_body = None
            if selectors and any(item["article"] for item in selectors):
                other = acts[target_act]
                preferred = "anx" if any(body["id"] == "anx" for body in other.get("numbering_bodies") or []) else None
                body, _matched, looked = lookup_provision(other, selectors, preferred)
                numbering_body = body
                status = looked or "missing"
            else:
                status = "resolved"
        elif act_kind == "named_external":
            target_act = "named:" + act_info["title"]
            numbering_body = None
            status = "external_named"
        elif act_kind == "numbered":
            target_act = resolve_numbered(act_info, numbers)
            numbering_body = None
            if target_act == "ambiguous":
                status = "ambiguous"
                unsure = "more than one ingested act matches the number"
            elif target_act.startswith("external:"):
                status = "not_ingested"
            else:
                other = acts[target_act]
                if selectors and any(item["article"] for item in selectors):
                    preferred = "anx" if any(body["id"] == "anx" for body in other.get("numbering_bodies") or []) else None
                    body, _matched, looked = lookup_provision(other, selectors, preferred)
                    numbering_body = body
                    status = looked or "missing"
                else:
                    status = "resolved"
        else:
            # unqualified, this act
            target_act = "this"
            if selectors and any(item["article"] for item in selectors):
                body, matched, looked = lookup_provision(act, selectors, speaker_body)
                if looked == "ambiguous":
                    numbering_body = None
                    status = "ambiguous"
                    unsure = unsure or "article number exists in more than one numbering body"
                elif looked == "missing":
                    # try other bodies
                    body2, matched2, looked2 = lookup_provision(act, selectors, None)
                    if looked2 == "ambiguous":
                        numbering_body = None
                        status = "ambiguous"
                        unsure = "article number exists in more than one numbering body"
                    elif looked2 in {"resolved", "repealed"} and body2 and body2 != speaker_body:
                        numbering_body = body2
                        status = looked2
                        approving = True
                    else:
                        numbering_body = speaker_body
                        status = looked or "missing"
                else:
                    numbering_body = body or speaker_body
                    status = looked or "resolved"
                    if numbering_body and numbering_body != speaker_body:
                        approving = True
            else:
                numbering_body = None
                status = "resolved"

    if target_act == row["act_id"]:
        target_act = "this"

    if quoted:
        target_act = "ambiguous"
        numbering_body = None
        status = "historical"

    hist = historical_reason(sentence, span)
    if not quoted and hist:
        if status == "eu" and hist == "redirect":
            pass
        else:
            status = "historical"

    # Budget-year / sunset sentences remain live citations unless a historical rule applied.
    structure = {
        "target_act": target_act,
        "numbering_body": numbering_body,
        "relative": rel,
        "selectors": selectors,
    }
    draft = {
        "is_citation": True,
        "status": status,
        "structure": structure,
        "_sentence": sentence,
        "_quoted": quoted,
        "_approving": approving,
        "_regional_application": regional_application,
        "span": span,
        "act_id": row["act_id"],
    }
    tag = tag_for(draft)
    if regional_application:
        tag = "regional_application"
    if status == "historical" and hist == "transitional":
        tag = "transitional_saving"
    if rel == "this_act" and tag == "internal_article":
        tag = "internal_relative"
    return finish(row, True, status, structure, tag, unsure, sentence, quoted, approving, regional_application)


def finish(row, is_citation, status, structure, tag, unsure, sentence, quoted, approving, regional_application):
    out = {
        "id": row["id"],
        "act_id": row["act_id"],
        "act_number": row["act_number"],
        "source_eid": row["source_eid"],
        "source_article": row["source_article"],
        "source_suffix": row["source_suffix"],
        "source_number": row["source_number"],
        "source_number_eid": row["source_number_eid"],
        "span": row["span"],
        "span_start": row["span_start"],
        "span_end": row["span_end"],
        "is_citation": is_citation,
        "hard_case_tag": tag,
        "status": status,
        "structure": structure,
        "provenance": PROVENANCE,
        "unsure": unsure,
        "sample_seed": row["sample_seed"],
        "sample_key": row["sample_key"],
        "unit_sha256": row["unit_sha256"],
    }
    return out


def main() -> None:
    root = repo_root()
    rows = [
        json.loads(line)
        for line in (root / "benchmark" / "recheck" / "blind_input.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    acts = load_acts()
    numbers = corpus_numbers(acts)
    annotated = [annotate(row, acts, numbers) for row in rows]
    # Manual corrections from reading the article text (still blind to the first annotator).
    overrides = load_overrides()
    by_id = {row["id"]: row for row in annotated}
    for case_id, patch in overrides.items():
        by_id[case_id].update(patch)
        if "structure" in patch and patch["structure"] is not None:
            by_id[case_id]["structure"] = patch["structure"]
    annotated = [by_id[row["id"]] for row in rows]
    path = root / "benchmark" / "recheck" / "second_annotations.jsonl"
    path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in annotated), encoding="utf-8")
    print(f"wrote {len(annotated)} annotations")
    from collections import Counter

    print("tags", dict(Counter(row["hard_case_tag"] for row in annotated)))
    print("status", dict(Counter(row["status"] for row in annotated)))
    print("unsure", sum(1 for row in annotated if row["unsure"]))
    for row in annotated:
        struct = row["structure"]
        print(
            f"{row['id']}\t{row['hard_case_tag']}\t{row['status']}\t"
            f"{None if not struct else struct['target_act']}\t"
            f"{None if not struct else struct['relative']}\t"
            f"{None if not struct else struct['numbering_body']}\t"
            f"{'' if not struct else json.dumps(struct['selectors'], ensure_ascii=False)}\t"
            f"{row['unsure'] or ''}\t{row['span']}"
        )


def load_overrides() -> dict:
    """Hand corrections after reading the citing sentences, before seeing the original file."""
    return {
        "b-043": {
            "status": "resolved",
            "hard_case_tag": "code_by_name",
            "unsure": None,
            "structure": {
                "target_act": "eli/dec-lei/262/1986/p",
                "numbering_body": None,
                "relative": None,
                "selectors": [],
            },
        },
        "b-057": {
            "status": "historical",
            "hard_case_tag": "repealing_clause",
            "unsure": None,
            "structure": {
                "target_act": "named:Código Comercial",
                "numbering_body": None,
                "relative": None,
                "selectors": [sel(article="21", article_end="23")],
            },
        },
        "b-059": {
            "status": "external_named",
            "hard_case_tag": "external_named",
            "unsure": None,
            "structure": {
                "target_act": "named:Código de Procedimento e de Processo Tributário",
                "numbering_body": None,
                "relative": None,
                "selectors": [sel(article="169", number="3")],
            },
        },
        "b-065": {
            "status": "resolved",
            "hard_case_tag": "approving_vs_annex",
            "unsure": "the sentence then names the Código da Estrada for a later article; art. 64 is read as this act, body anx_2",
            "structure": {
                "target_act": "this",
                "numbering_body": "anx_2",
                "relative": None,
                "selectors": [sel(article="64", number="1")],
            },
        },
        "b-081": {
            "status": "missing",
            "hard_case_tag": "alinea",
            "unsure": "artigo 341.º is not in the consolidated Código de Processo Penal (the tree jumps to 342.º)",
            "structure": {
                "target_act": "this",
                "numbering_body": "anx",
                "relative": None,
                "selectors": [sel(article="341", alinea="b"), sel(article="341", alinea="c")],
            },
        },
        "b-097": {
            "status": "resolved",
            "hard_case_tag": "transitional_saving",
            "unsure": None,
            "structure": {
                "target_act": "this",
                "numbering_body": "anx_3",
                "relative": None,
                "selectors": [sel(article="28", number="2")],
            },
        },
        "b-124": {
            "status": "resolved",
            "hard_case_tag": "approving_vs_annex",
            "unsure": None,
            "structure": {
                "target_act": "this",
                "numbering_body": "anx_6",
                "relative": None,
                "selectors": [sel(article="116")],
            },
        },
        "b-140": {
            "status": "historical",
            "hard_case_tag": "repealing_clause",
            "unsure": "the span names the old code approved by Decreto-Lei n.º 44129, not this Código de Processo Civil",
            "structure": {
                "target_act": "external:decreto-lei/44129/p",
                "numbering_body": None,
                "relative": None,
                "selectors": [],
            },
        },
        "b-145": {
            "status": "historical",
            "hard_case_tag": "repealing_clause",
            "unsure": None,
            "structure": {
                "target_act": "named:Código do IRS",
                "numbering_body": None,
                "relative": None,
                "selectors": [sel(article="53", number="8")],
            },
        },
        "b-151": {
            "status": "resolved",
            "hard_case_tag": "reference_redirection",
            "unsure": "the span is the exception to a year-redirection ('consideram-se feitas ao ano de 2025')",
            "structure": {
                "target_act": "this",
                "numbering_body": "anx",
                "relative": None,
                "selectors": [sel(article="3", number="6"), sel(article="3", number="7")],
            },
        },
        "b-200": {
            "status": "not_ingested",
            "hard_case_tag": "alinea",
            "unsure": "alínea of artigo 4.º of Lei n.º 8/75, the diploma referred to in the previous n.º, not the Constituição",
            "structure": {
                "target_act": "external:lei/8/75/p",
                "numbering_body": None,
                "relative": None,
                "selectors": [sel(article="4", alinea="b")],
            },
        },
        "b-005": {
            "status": "not_ingested",
            "hard_case_tag": "external_numbered",
            "unsure": "artigo 2.º of the GeRAP statutes annexed to Decreto-Lei n.º 25/2007, not this Código dos Contratos Públicos",
            "structure": {
                "target_act": "external:decreto-lei/25/2007/p",
                "numbering_body": None,
                "relative": None,
                "selectors": [sel(article="2")],
            },
        },
        "b-187": {
            "status": "eu",
            "hard_case_tag": "reference_redirection",
            "unsure": None,
            "structure": {
                "target_act": "eu:reg/2023/1113",
                "numbering_body": None,
                "relative": None,
                "selectors": [],
            },
        },
    }


if __name__ == "__main__":
    main()
