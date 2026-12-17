"""Find citation spans in normalised article text and resolve them.

False-positive classes from the taxonomy (a journal, a cadastral article, a road
number, a bare ordinal) are dropped before a span can become a reference.
The benchmark directory is not read here.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

from legiaudit.model.types import (
    Act,
    CitationSelector,
    CitationStructure,
    Reference,
    ReferenceStatus,
)

_ART = r"\d+\.º(?:-[A-Z])?"
_ART_LIST = rf"{_ART}(?:\s*(?:,|e|a)\s*{_ART})*"
_NMARK = r"[Nn]\.ºs|[Nn]\.os|[Nn]\.º|[Nn]úmeros|[Nn]úmero"
_ALINEA = r"[Aa]líneas?\s+[a-z]\)(?:\s*(?:,|e|a)\s*[a-z]\))*"
_NUMBER = rf"(?:{_NMARK})\s+\d+(?:\s*(?:,|e|a)\s*\d+)*"
_PROVISION = (
    rf"(?:{_ALINEA}\s+[Dd][oa]\s+(?:{_NUMBER}\s+[Dd][oa]\s+)?)?"
    rf"(?:{_NUMBER}\s+[Dd][oa]\s+)?"
    rf"[Aa]rtigos?\s+{_ART_LIST}(?:,\s*[Nn]\.º\s+\d+)?"
)
_REL_NUMBER = rf"(?:{_ALINEA}\s+[Dd][oa]\s+)?(?:{_NMARK})\s+(?:[Aa]nteriores|[Aa]nterior|[Ss]eguinte)"
_RELATIVE = (
    r"[Aa]rtigos?\s+anteriores|[Aa]rtigo\s+anterior|[Aa]rtigos?\s+seguintes|[Aa]rtigo\s+seguinte|"
    r"[Pp]resente\s+[Aa]rtigo|[Dd]este\s+[Aa]rtigo|[Nn]este\s+[Aa]rtigo|"
    rf"{_REL_NUMBER}|"
    r"(?:[Dd][eao]s?\s+)?[Pp]resente\s+(?:[Cc]ódigo|[Dd]iploma|[Ll]ei|[Dd]ecreto-[Ll]ei|[Dd]ecreto)"
)
_WORD = r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç-]*"
_CODE = (
    r"Constitui[cç][aã]o\s+da\s+Rep[uú]blica(?:\s+Portuguesa)?"
    r"|Regulamento\s+de\s+Sinaliza[cç][aã]o\s+do\s+Tr[aâ]nsito"
    rf"|C[oó]digo(?:\s+(?:do|da|de|dos|das)\s+(?:{_WORD}\s+){{0,3}}{_WORD})+"
    rf"|Estatuto(?:\s+(?:do|da|de|dos|das)\s+(?:{_WORD}\s+){{0,3}}{_WORD})+"
)
# DLR / DRR / DL are the usual abbreviations. They have to stand alone, so a
# longer word that merely contains those letters is not an act.
_ABBR = r"(?<![A-Za-zÀ-ÿ])(?:DLR|DRR|DL)(?![A-Za-zÀ-ÿ])"
_ACT_WORD = (
    r"Decreto\s+Legislativo\s+Regional|Decreto\s+Regulamentar\s+Regional|"
    r"Decreto-Lei|Decreto\s+Lei|Decreto\s+Regulamentar|Portaria|Lei|Decreto|"
    + _ABBR
)
_ACT_NUM = r"\d+(?:-[A-Z])?/\d{2,4}(?:/[A-Z0-9])?|\d{4,6}"
_MONTH = r"[A-Za-zÀ-ÿ]+"
_DATE = rf"(?:,\s*de\s+\d{{1,2}}\s+de\s+{_MONTH})?"
_ACT = rf"(?:{_ACT_WORD})\s+n\.º\s+(?:{_ACT_NUM}){_DATE}"
_EU = (
    r"(?:Directiva|Diretiva)\s+(?:n\.º\s+)?\d+\s*/\s*\d+\s*/\s*(?:CEE|CE|UE)"
    r"|Regulamento\s*\(\s*(?:CE|CEE|UE|EU)\s*\)\s*(?:n\.º\s+)?\d+\s*/\s*\d+"
)
_HEAD = rf"(?:(?:{_RELATIVE})|(?:{_PROVISION}))"
_TARGET = rf"(?:{_EU}|{_ACT}|{_CODE})"
_CITATION = re.compile(rf"(?:{_HEAD}\s+[Dd][oa]s?\s+{_TARGET}|{_TARGET}|{_HEAD})")
_SLUGS = (
    ("decreto legislativo regional", "decreto-legislativo-regional"),
    ("decreto regulamentar regional", "decreto-regulamentar-regional"),
    ("dlr", "decreto-legislativo-regional"),
    ("drr", "decreto-regulamentar-regional"),
    ("decreto-lei", "decreto-lei"),
    ("decreto lei", "decreto-lei"),
    ("dl", "decreto-lei"),
    ("decreto regulamentar", "decreto-regulamentar"),
    ("portaria", "portaria"),
    ("lei", "lei"),
    ("decreto", "decreto"),
)
def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("º", "")
    text = text.lower()
    return re.sub(r"\s+", " ", text).strip()


def _empty() -> CitationSelector:
    return CitationSelector()


@dataclass
class _Hit:
    body_id: str
    state: str
    eId: str


@dataclass
class CorpusIndex:
    by_id: dict[str, Act]
    numbers: dict[tuple[str, str, str], list[str]] = field(default_factory=dict)
    provisions: dict[tuple[str, str, str | None], list[_Hit]] = field(default_factory=dict)
    order: dict[tuple[str, str], list[Act]] = field(default_factory=dict)
    titles: dict[str, list[tuple[str, str | None]]] = field(default_factory=dict)

    @classmethod
    def from_acts(cls, acts: list[Act]) -> CorpusIndex:
        index = cls(by_id={act.canonical_id: act for act in acts})
        numbers: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        provisions: dict[tuple[str, str, str | None], list[_Hit]] = defaultdict(list)
        order: dict[tuple[str, str], list] = defaultdict(list)
        titles: dict[str, list[tuple[str, str | None]]] = defaultdict(list)
        for act in acts:
            for key in _act_number_keys(act):
                numbers[(act.type_slug, key, act.region)].append(act.canonical_id)
            for article in act.articles:
                hit = _Hit(article.body_id, article.state.value, article.eId)
                provisions[(act.canonical_id, article.number, article.suffix)].append(hit)
                order[(act.canonical_id, article.body_id)].append(article)
            default_body = _default_body(act)
            for name in _title_forms(act):
                bucket = titles[name]
                if act.canonical_id not in {item[0] for item in bucket}:
                    bucket.append((act.canonical_id, default_body))
        index.numbers = dict(numbers)
        index.provisions = dict(provisions)
        index.order = dict(order)
        index.titles = dict(titles)
        return index


def extract_references(act: Act, index: CorpusIndex) -> list[Reference]:
    found: list[Reference] = []
    for article in act.articles:
        found.extend(_scan_unit(act, index, article.eId, article.text, article, None))
        if article.numbers_split:
            for number in article.numbers:
                found.extend(_scan_unit(act, index, number.eId, number.text, article, number.number))
    found.sort(key=lambda item: (item.source_eId, item.start or 0, item.end or 0))
    return found


def _scan_unit(act, index, source_eid, text, article, source_number) -> list[Reference]:
    if not text:
        return []
    raw_matches = [match for match in _CITATION.finditer(text) if not _false_positive(text, match.start(), match.end())]
    chosen = []
    cursor = -1
    for match in sorted(raw_matches, key=lambda item: (item.start(), -(item.end() - item.start()))):
        if match.start() < cursor:
            continue
        chosen.append(match)
        cursor = match.end()
    quoted_prefix = _amending_quote_prefix(text)
    historical = _historical_unit(text)
    refs = []
    for match in chosen:
        structure, status, target_id, target_eid, note = _resolve(
            act,
            index,
            article,
            source_number,
            text[match.start() : match.end()],
            quoted=quoted_prefix(match.start(), match.end()),
            historical=historical,
        )
        refs.append(
            Reference(
                id=f"{source_eid}:{match.start()}",
                source_eId=source_eid,
                raw=text[match.start() : match.end()],
                start=match.start(),
                end=match.end(),
                status=status,
                target_canonical_id=target_id,
                target_eId=target_eid,
                structure=structure,
                note=note,
            )
        )
    return refs


def _false_positive(text: str, start: int, end: int) -> bool:
    """Taxonomy class non_provision_number, applied before a candidate is kept."""
    span = fold(text[start:end])
    window = fold(text[max(0, start - 40) : min(len(text), end + 20)])
    if "diario da republica" in span or "boletim do trabalho e emprego" in span:
        return True
    if "artigo matricial" in window or "artigo da matriz" in window:
        return True
    if re.search(r"\ben\d+", window) or re.search(r"\bic\d+", window):
        # A road number beside the span is not itself a provision. Drop only when
        # the candidate does not also name an artigo, an act or a code.
        if not re.search(r"artigo|lei |decreto|codigo|estatuto|directiva|regulamento", span):
            return True
    return False


def _resolve(act, index, article, source_number, span, *, quoted, historical):
    relative = _relative_kind(span)
    target_label, default_body, selectors = _split_target(span, index, act.canonical_id)
    if relative in {"previous_number", "next_number", "previous_numbers"}:
        selectors = _alinea_selectors(span)
    elif relative == "this_act":
        selectors = []
        default_body = _this_act_body(act, span)
        target_label = "this"
    elif relative == "this_article":
        selectors = [CitationSelector(article=article.number, suffix=article.suffix)]
        default_body = article.body_id
        target_label = "this"
    elif relative in {"previous_article", "next_article"}:
        selectors, default_body, target_label = _neighbour_article(act, index, article, relative)

    status, body, target_eid = _status_for(
        act, index, article, source_number, target_label, default_body, selectors, relative
    )
    note = None
    if quoted and not str(target_label).startswith("eu:"):
        target_label = "ambiguous"
        body = None
        target_eid = None
        status = ReferenceStatus.historical
        relative = None
        note = "quoted_amending_text"
    elif historical and status != ReferenceStatus.eu:
        status = ReferenceStatus.historical
        note = historical
    canonical = _canonical_target(act, target_label)
    structure = CitationStructure(
        target_act=target_label,
        numbering_body=body,
        relative=relative,
        selectors=selectors,
    )
    return structure, status, canonical, target_eid, note


def _relative_kind(span: str) -> str | None:
    folded = fold(span)
    if "numeros anteriores" in folded or "n.s anteriores" in folded:
        return "previous_numbers"
    if "numero anterior" in folded or "n. anterior" in folded:
        return "previous_number"
    if "numero seguinte" in folded or "n. seguinte" in folded:
        return "next_number"
    # "anteriores?" would mean "anteriore" plus an optional s, so the singular
    # "artigo anterior" would not match. The plural adds "es".
    if re.search(r"\bartigos?\s+seguintes?\b", folded):
        return "next_article"
    if re.search(r"\bartigos?\s+anterior(?:es)?\b", folded):
        return "previous_article"
    if re.search(r"\b(presente|deste|neste) artigo\b", folded):
        return "this_article"
    if re.search(r"\bpresente (codigo|diploma|lei|decreto)\b", folded):
        return "this_act"
    return None


def _split_target(span: str, index: CorpusIndex, citing_id: str):
    eu = _EU_DIR.search(span) or _EU_REG.search(span)
    act_match = _ACT_ONE.search(span)
    code = _CODE_ONE.search(span)
    # Prefer a target that starts after a provision, so "artigo 5.º da Lei n.º …" keeps the article.
    target = _later(eu, act_match, code)
    provision = span[: target.start()].strip() if target else span
    provision = re.sub(r"\s+d[oa]s?$", "", provision, flags=re.IGNORECASE).strip()
    selectors = _selectors_from(provision) if provision else []
    if eu and (target is eu):
        first, second = eu.group("a"), eu.group("b")
        inst = eu.groupdict().get("inst")
        if inst:
            label = f"eu:dir/{first}/{second}/{inst.upper()}"
        else:
            label = f"eu:reg/{first}/{second}"
        return label, None, selectors
    if act_match and target is act_match:
        label, body = _act_label(act_match.group("word"), act_match.group("num"), index, citing_id)
        return label, body, selectors
    if code and target is code:
        label, body = _code_label(code.group(0), index, citing_id)
        return label, body, selectors
    return "this", None, selectors


def _later(*matches):
    found = [match for match in matches if match]
    if not found:
        return None
    return max(found, key=lambda match: match.start())


_EU_DIR = re.compile(
    r"(?P<kind>Directiva|Diretiva)\s+(?:n\.º\s+)?(?P<a>\d+)\s*/\s*(?P<b>\d+)\s*/\s*(?P<inst>CEE|CE|UE)",
    re.IGNORECASE,
)
_EU_REG = re.compile(
    r"Regulamento\s*\(\s*(?:CE|CEE|UE|EU)\s*\)\s*(?:n\.º\s+)?(?P<a>\d+)\s*/\s*(?P<b>\d+)",
    re.IGNORECASE,
)
_ACT_ONE = re.compile(
    rf"(?P<word>{_ACT_WORD})\s+n\.º\s+(?P<num>{_ACT_NUM})",
    re.IGNORECASE,
)
_CODE_ONE = re.compile(_CODE)


def _selectors_from(fragment: str) -> list[CitationSelector]:
    if re.search(
        r"anterior|seguinte|presente\s+artigo|deste\s+artigo|neste\s+artigo|presente\s+(?:código|diploma|lei)",
        fragment,
        re.IGNORECASE,
    ):
        return []
    article_tokens = re.findall(rf"{_ART}", fragment, re.IGNORECASE)
    number_chunk = fragment
    for token in article_tokens:
        number_chunk = number_chunk.replace(token, " ", 1)
    letters = re.findall(r"([a-z])\)", fragment, re.IGNORECASE)
    numbers = re.findall(r"\d+", number_chunk)
    article_range = re.search(rf"({_ART})\s+a\s+({_ART})", fragment, re.IGNORECASE)
    number_range = re.search(r"(\d+)\s+a\s+(\d+)", number_chunk, re.IGNORECASE)
    letter_range = re.search(r"([a-z])\)\s+a\s+([a-z])\)", fragment, re.IGNORECASE)
    if not article_tokens and not numbers and not letters:
        return []
    if article_range and len(article_tokens) == 2:
        start_n, start_s = _article_token(article_tokens[0])
        end_n, _end_s = _article_token(article_tokens[1])
        base = [CitationSelector(article=start_n, suffix=start_s, article_end=end_n)]
    else:
        base = []
        for token in article_tokens:
            number, suffix = _article_token(token)
            base.append(CitationSelector(article=number, suffix=suffix))
    if not base:
        base = [_empty()]
    base = _attach_numbers(base, numbers, number_range)
    return _attach_letters(base, letters, letter_range)


def _article_token(token: str) -> tuple[str, str | None]:
    match = re.fullmatch(r"(\d+)\.º(?:-([A-Z]))?", token.strip(), re.IGNORECASE)
    if not match:
        return token, None
    suffix = match.group(2)
    return match.group(1), suffix.upper() if suffix else None


def _attach_numbers(selectors, numbers, number_range):
    if not numbers:
        return selectors
    target = selectors[-1]
    if number_range and len(numbers) == 2:
        target.number = number_range.group(1)
        target.number_end = number_range.group(2)
        return selectors
    if len(numbers) == 1:
        target.number = numbers[0]
        return selectors
    expanded = []
    for number in numbers:
        expanded.append(target.model_copy(update={"number": number, "number_end": None}))
    return [*selectors[:-1], *expanded]


def _attach_letters(selectors, letters, letter_range):
    if not letters:
        return selectors
    target = selectors[-1]
    if letter_range:
        target.alinea = letter_range.group(1).lower()
        target.alinea_end = letter_range.group(2).lower()
        return selectors
    if len(letters) == 1:
        target.alinea = letters[0].lower()
        return selectors
    expanded = []
    for letter in letters:
        expanded.append(target.model_copy(update={"alinea": letter.lower(), "alinea_end": None}))
    return [*selectors[:-1], *expanded]


def _act_label(word: str, raw_number: str, index: CorpusIndex, citing_id: str):
    slug = _slug(word)
    token, year, tail, region = _parse_number(raw_number)
    keys = _citation_keys(token, year, tail)
    found: list[str] = []
    for key in keys:
        found.extend(index.numbers.get((slug, key, region), []))
    found = list(dict.fromkeys(found))
    if len(found) == 1:
        label = "this" if found[0] == citing_id else found[0]
        return label, None
    if len(found) > 1:
        return "ambiguous", None
    return _external_id(slug, token, year, tail, region), None


def _code_label(name: str, index: CorpusIndex, citing_id: str):
    key = _title_key(name)
    found = index.titles.get(key, [])
    if len(found) == 1:
        canonical, body = found[0]
        label = "this" if canonical == citing_id else canonical
        return label, body
    if len(found) > 1:
        return "ambiguous", None
    return f"named:{name.strip()}", None


def _status_for(act, index, article, source_number, target_label, default_body, selectors, relative):
    if str(target_label).startswith("eu:"):
        return ReferenceStatus.eu, None, None
    if relative in {"previous_number", "next_number", "previous_numbers"}:
        status = _number_neighbour_status(article, source_number, relative)
        return status, article.body_id, None
    if relative == "this_act":
        return ReferenceStatus.resolved, default_body, None
    if target_label in {"ambiguous"}:
        return ReferenceStatus.ambiguous, None, None
    if str(target_label).startswith("external:") or str(target_label).startswith("named:"):
        return (
            ReferenceStatus.external_named if str(target_label).startswith("named:") else ReferenceStatus.not_ingested,
            None,
            None,
        )
    canonical = act.canonical_id if target_label == "this" else target_label
    target = index.by_id.get(canonical)
    if target is None:
        return ReferenceStatus.not_ingested, None, None
    if relative in {"previous_article", "next_article"} and not any(selector.article for selector in selectors):
        return ReferenceStatus.missing, article.body_id, None
    pointed = [selector for selector in selectors if selector.article]
    if not pointed:
        return ReferenceStatus.resolved, default_body, None
    bodies: list[str] = []
    first_hit: _Hit | None = None
    ambiguous = False
    missing = False
    for selector in pointed:
        hits = index.provisions.get((canonical, selector.article, selector.suffix), [])
        if not hits:
            missing = True
            continue
        distinct = {hit.body_id for hit in hits}
        if len(distinct) > 1:
            ambiguous = True
            continue
        bodies.append(hits[0].body_id)
        if first_hit is None:
            first_hit = hits[0]
    if ambiguous or len(set(bodies)) > 1:
        return ReferenceStatus.ambiguous, None, None
    if missing or first_hit is None:
        if target.articles:
            return ReferenceStatus.missing, None, None
        return ReferenceStatus.unverifiable_structure, None, None
    status = ReferenceStatus.repealed if first_hit.state in {"repealed", "suspended"} else ReferenceStatus.resolved
    return status, first_hit.body_id, first_hit.eId


def _number_neighbour_status(article, source_number, relative) -> ReferenceStatus:
    if not article.numbers_split or source_number is None:
        return ReferenceStatus.ambiguous
    numbers = [item.number for item in article.numbers]
    if source_number not in numbers:
        return ReferenceStatus.ambiguous
    index = numbers.index(source_number)
    if relative == "next_number":
        return ReferenceStatus.missing if index == len(numbers) - 1 else ReferenceStatus.resolved
    return ReferenceStatus.missing if index == 0 else ReferenceStatus.resolved


def _neighbour_article(act, index, article, relative):
    sequence = index.order.get((act.canonical_id, article.body_id), [])
    position = next((i for i, item in enumerate(sequence) if item.eId == article.eId), None)
    step = -1 if relative == "previous_article" else 1
    neighbour = None
    if position is not None and 0 <= position + step < len(sequence):
        neighbour = sequence[position + step]
    if neighbour is None:
        return [_empty()], article.body_id, "this"
    return [CitationSelector(article=neighbour.number, suffix=neighbour.suffix)], article.body_id, "this"


def _this_act_body(act: Act, span: str) -> str | None:
    if "código" in fold(span) or "codigo" in fold(span):
        return _default_body(act)
    return None


def _canonical_target(act: Act, label: str) -> str | None:
    if label == "this":
        return act.canonical_id
    if label.startswith("eli/") or label.startswith("pt:"):
        return label
    return None


def _amending_quote_prefix(text: str):
    def quoted(start: int, end: int) -> bool:
        opened = text.rfind("«", 0, start)
        if opened != -1 and text.find("»", opened, start) == -1 and text.find("»", end) != -1:
            return True
        prefix = fold(text[:start])
        return "seguinte redacao" in prefix or "seguinte redaccao" in prefix

    return quoted


def _historical_unit(text: str) -> str | None:
    """Taxonomy class when the whole text unit is a redirection, saving clause or repeal.

    The cues are the ones the citation benchmark already uses. A EU target is
    left as ``eu`` by the caller. The returned string is a false-alarm class
    from CORRECTIONS.md, stored on the reference note.
    """
    folded = fold(text).replace("-", " ")
    folded = re.sub(r"\s+", " ", folded)
    if any(
        cue in folded
        for cue in (
            "consideram se feitas",
            "consideram se efectuadas",
            "consideram se efetuadas",
            "entendem se feitas",
        )
    ):
        return "reference_redirected"
    if "mantem se em vigor" in folded or "transitoriamente" in folded:
        return "saving_clause"
    if any(cue.replace("-", " ") in folded for cue in ("sao revogad", "e revogad", "fica revogad", "ficam revogad")):
        return "repealing_clause"
    return None


def _alinea_selectors(span: str) -> list[CitationSelector]:
    """Keep alíneas on a relative n.º ('alínea b) do número anterior')."""
    letter_range = re.search(r"([a-z])\)\s+a\s+([a-z])\)", span, re.IGNORECASE)
    letters = re.findall(r"([a-z])\)", span, re.IGNORECASE)
    if not letters:
        return [_empty()]
    return _attach_letters([_empty()], letters, letter_range)


def _default_body(act: Act) -> str | None:
    names = " ".join(_title_forms(act))
    if "constituicao" in names:
        return None
    if any(body.id == "anx" for body in act.numbering_bodies):
        return "anx"
    for body in act.numbering_bodies:
        if body.id != "dec":
            return body.id
    return None


def _title_key(value: str) -> str:
    """Fold a title. de/do/da/dos/das are the same particle, so both spellings hit one entry.

    "Código de Processo Civil" is the consolidated title. Citations often write
    "Código do Processo Civil". Two different acts that collapse to one key stay
    ambiguous, because both are stored on that key.
    """
    key = fold(value.split(" - ")[0])
    return re.sub(r"\b(de|do|da|dos|das)\b", "de", key)


def _title_forms(act: Act) -> list[str]:
    forms = []
    for value in (act.designacao, act.approved_title, act.title):
        if not value:
            continue
        forms.append(_title_key(value))
    return forms


def _slug(word: str) -> str:
    folded = fold(word)
    for label, slug in _SLUGS:
        if folded == label:
            return slug
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-")


def _parse_number(raw: str) -> tuple[str, str, str | None, str]:
    match = re.fullmatch(r"(\d+)(?:-([A-Z]))?/(\d{2,4})(?:/([A-Z]|\d))?", raw, re.IGNORECASE)
    if not match:
        return raw, "", None, "p"
    token = match.group(1)
    if match.group(2):
        token = f"{token}-{match.group(2).upper()}"
    tail = match.group(4)
    if tail and tail.upper() in {"A", "M"}:
        return token, match.group(3), tail.upper(), tail.lower()
    if tail and tail.isdigit():
        return token, match.group(3), tail, "p"
    return token, match.group(3), None, "p"


def _citation_keys(token: str, year: str, tail: str | None) -> list[str]:
    if not year:
        return [token]

    def with_tail(value: str) -> str:
        return f"{token}/{value}" + (f"/{tail}" if tail else "")

    keys = [with_tail(year)]
    if len(year) == 2:
        full = 2000 + int(year) if int(year) <= 30 else 1900 + int(year)
        keys.append(with_tail(str(full)))
    elif len(year) == 4:
        keys.append(with_tail(year[2:]))
    return keys


def _external_id(slug: str, token: str, year: str, tail: str | None, region: str) -> str:
    if not year:
        return f"external:{slug}/{token}/{region}"
    if tail in {"A", "M"}:
        return f"external:{slug}/{token}/{year}/{tail}/{region}"
    if tail and tail.isdigit():
        return f"external:{slug}/{token}/{year}/{tail}/{region}"
    return f"external:{slug}/{token}/{year}/{region}"


def _act_number_keys(act: Act) -> set[str]:
    raw = (act.number or "").upper().replace(" ", "")
    if not raw:
        return set()
    keys = {raw}
    match = re.fullmatch(r"(\d+(?:-[A-Z])?)/(\d{2,4})(?:/([A-Z]|\d))?", raw)
    if match and act.year:
        token, tail = match.group(1), match.group(3)
        full = f"{token}/{act.year}" + (f"/{tail}" if tail else "")
        short = f"{token}/{str(act.year)[2:]}" + (f"/{tail}" if tail else "")
        keys.add(full)
        keys.add(short)
    return keys
