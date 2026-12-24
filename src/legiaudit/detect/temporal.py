"""Temporal candidates: pending repeal, entry into force, spent transitional rules.

Every row is a candidate. The as-of day is the corpus release date, written on
the finding. Retroactive produção de efeitos is lawful and is not flagged.
A transitional rule that names a past end date may still matter for old cases;
the row says so.
"""

from __future__ import annotations

import re
from datetime import date

from legiaudit.detect.common import DISCLAIMER, evidence, finding_id
from legiaudit.detect.dates import CORPUS_AS_OF, add_years, parse_pt_date, period_expired, vacatio_day
from legiaudit.detect.numbering_rules import looks_revoked
from legiaudit.model.types import AuditFinding, FindingStatus, ReferenceStatus, TaxonomyClass
from legiaudit.parse.resolve import future_changes

_ENTRY = re.compile(r"entra em vigor", re.IGNORECASE)
_NEXT_DAY = re.compile(r"no dia seguinte", re.IGNORECASE)
_AFTER_DAYS = re.compile(r"(\d+)\s+dias?\s+ap[oó]s", re.IGNORECASE)
_ARTICLE = re.compile(r"artigo\s+(\d+)\.º", re.IGNORECASE)
_CADUCA = re.compile(
    r"(?:caduc[ae]|revogad[oa](?:\s+com\s+efeitos|\s+a\s+partir)?|"
    r"cessa(?:r[aá])?\s+a\s+vig[eê]ncia|deixa de vigorar|vigora(?:r[aá])?\s+at[eé])\b.{0,90}",
    re.IGNORECASE | re.DOTALL,
)
_OTHER_ACT = re.compile(
    r"decreto-lei|decreto\s+lei|\blei\s+n|portaria|regulamento|diretiva|directiva|"
    r"c[oó]digo|protocolo|conven[cç][aã]o",
    re.IGNORECASE,
)
_UNTIL = re.compile(
    r"at[eé]\s+(\d{1,2}\s+de\s+[A-Za-zçÇ]+\s+de\s+\d{4})",
    re.IGNORECASE,
)
_TRANSITIONAL = re.compile(
    r"regime transit[oó]rio|disposi[cç][aã]o transit[oó]ria|norma transit[oó]ria|"
    r"per[ií]odo transit[oó]rio|car[aá]cter transit[oó]rio|carater transit[oó]rio",
    re.IGNORECASE,
)
_RECURRING = re.compile(r"de cada ano|do ano em curso|anualmente", re.IGNORECASE)
_YEARS = re.compile(
    r"(?:durante\s+(?:o\s+per[ií]odo\s+de\s+)?|pelo\s+per[ií]odo\s+de\s+|vig[eê]ncia\s+de\s+)"
    r"(\d+|cinco)\s+anos",
    re.IGNORECASE,
)
_FROM = re.compile(
    r"a contar d[eoa]\s+(\d{1,2}\s+de\s+[A-Za-zçÇ]+\s+de\s+\d{4})",
    re.IGNORECASE,
)
_EBF = re.compile(r"estatuto dos benef[ií]cios fiscais|\bEBF\b", re.IGNORECASE)
_SPLIT = re.compile(
    r"exce[p]?[cç][oõ]es|exce[p]?[cç][aã]o|excepto|exceto|salvo\b|ressalvad",
    re.IGNORECASE,
)
_NOT_ENTRY_DATE = re.compile(
    r"efeitos\b|vigora|vig[eê]ncia|aplica-se|a partir|celebrad|at[eé]\b|cessa",
    re.IGNORECASE,
)
_INSERTED = re.compile(r"passa(?:m)? a ter a seguinte reda", re.IGNORECASE)
_REPEAL_LIST = re.compile(
    r"s[aã]o\s+revogad|consideram-se\s+revogad|[ée]\s+revogad|n[aã]o\s+vig[eê]ncia|"
    r"deixam de vigorar|ficam revogad",
    re.IGNORECASE,
)
_TABLE = re.compile(
    r"quadro\s+plurianual|mapa\s+or[cç]amental|dota[cç][aã]o|milhares de euros|"
    r"or[cç]amento do estado",
    re.IGNORECASE,
)


def temporal_findings(
    act: dict,
    relations: list[dict],
    release_sha: str,
    *,
    as_of: date = CORPUS_AS_OF,
) -> list[AuditFinding]:
    rows: list[AuditFinding] = []
    rows.extend(_pending_from_relations(act, relations, release_sha, as_of))
    seen = {(row.eId, row.taxonomy_class) for row in rows}
    for article in act.get("articles") or []:
        if str(article.get("state") or "") != "in_force":
            continue
        if looks_revoked(article.get("text") or "", article.get("epigrafe"), str(article.get("state") or "")):
            continue
        text = str(article.get("text") or "")
        epigraph = str(article.get("epigrafe") or "")
        for row in _entry_rows(act, article, text, release_sha, as_of):
            rows.append(row)
        key = (article.get("eId"), TaxonomyClass.pending_repeal)
        if key not in seen:
            pending = _pending_from_text(act, article, text, release_sha, as_of)
            if pending is not None:
                rows.append(pending)
                seen.add(key)
        spent = _spent_row(act, article, f"{epigraph}\n{text}", release_sha, as_of)
        if spent is not None:
            rows.append(spent)
    return rows


def _pending_from_relations(act, relations, release_sha, as_of) -> list[AuditFinding]:
    rules = future_changes(relations, as_of).get(str(act.get("canonical_id") or ""), [])
    if not rules:
        return []
    by_number = {}
    for article in act.get("articles") or []:
        by_number.setdefault((str(article.get("number")), article.get("suffix")), []).append(article)
    rows = []
    for rule in rules:
        if rule.whole:
            article = next(
                (item for item in act.get("articles") or [] if str(item.get("state") or "") == "in_force"),
                None,
            )
            if article is None:
                continue
            rows.append(
                _make(
                    act,
                    article,
                    TaxonomyClass.pending_repeal,
                    ReferenceStatus.pending_repeal,
                    quote=f"Revogação ou suspensão do diploma com efeitos em {rule.effective}.",
                    proof=(
                        f"A relation of type {rule.relation_type} takes effect on {rule.effective}, "
                        f"after the corpus as-of date {as_of.isoformat()}. "
                        "The consolidated text still has an article in force."
                    ),
                    release_sha=release_sha,
                    group=f"{act.get('canonical_id')}|pending|{rule.effective}|diploma",
                )
            )
            continue
        hits = by_number.get((str(rule.article), rule.suffix)) or by_number.get((str(rule.article), None)) or []
        for article in hits:
            if str(article.get("state") or "") != "in_force":
                continue
            rows.append(
                _make(
                    act,
                    article,
                    TaxonomyClass.pending_repeal,
                    ReferenceStatus.pending_repeal,
                    quote=f"Artigo {rule.article}.º com efeitos em {rule.effective}.",
                    proof=(
                        f"A {rule.relation_type} relation takes effect on {rule.effective}, "
                        f"after the corpus as-of date {as_of.isoformat()}. "
                        "The consolidated article is still marked in force."
                    ),
                    release_sha=release_sha,
                    group=f"{act.get('canonical_id')}|{article.get('eId')}|pending|{rule.effective}",
                )
            )
    return rows


def _pending_from_text(act, article, text, release_sha, as_of) -> AuditFinding | None:
    match = _CADUCA.search(text)
    if match is None:
        return None
    when = parse_pt_date(match.group(0))
    if when is None or when <= as_of:
        return None
    return _make(
        act,
        article,
        TaxonomyClass.pending_repeal,
        ReferenceStatus.pending_repeal,
        quote=match.group(0)[:240],
        proof=(
            f"The article states a repeal or caducidade on {when.isoformat()}, "
            f"after the corpus as-of date {as_of.isoformat()}, and is still marked in force."
        ),
        release_sha=release_sha,
        group=f"{act.get('canonical_id')}|{article.get('eId')}|pending-text|{when.isoformat()}",
    )


def _entry_rows(act, article, text, release_sha, as_of) -> list[AuditFinding]:
    if not _ENTRY.search(text):
        return []
    publication = _publication(act)
    rows = []
    for sentence in re.split(r"(?<=\.)\s+", text):
        if not _ENTRY.search(sentence):
            continue
        if _inside_inserted_wording(text, sentence):
            continue
        stated = _entry_stated_date(sentence)
        days_match = _AFTER_DAYS.search(sentence)
        days = int(days_match.group(1)) if days_match else None
        next_day = _NEXT_DAY.search(sentence) is not None
        computed = None
        if publication is not None:
            computed = vacatio_day(publication, next_day=next_day, days=None if next_day else days)
        split = _SPLIT.search(sentence) is not None and stated is not None
        if (
            stated is not None
            and publication is not None
            and stated < publication
            and not split
            and _entry_gap_is_about_this_publication(article, stated, publication)
        ):
            rows.append(
                _make(
                    act,
                    article,
                    TaxonomyClass.entry_into_force,
                    None,
                    quote=sentence[:300],
                    proof=(
                        f"The entry date {stated.isoformat()} is before publication "
                        f"{publication.isoformat()}. As-of {as_of.isoformat()}. "
                        "Produção de efeitos may be retroactive; entrada em vigor before publication is not."
                    ),
                    release_sha=release_sha,
                    group=f"{act.get('canonical_id')}|{article.get('eId')}|entry-before|{stated.isoformat()}",
                )
            )
        elif (
            stated is not None
            and computed is not None
            and stated != computed
            and (next_day or days is not None)
            and not split
        ):
            rows.append(
                _make(
                    act,
                    article,
                    TaxonomyClass.entry_into_force,
                    None,
                    quote=sentence[:300],
                    proof=(
                        f"The sentence states {stated.isoformat()} and also a vacatio that falls on "
                        f"{computed.isoformat()} (publication {publication.isoformat()}). "
                        f"As-of {as_of.isoformat()}."
                    ),
                    release_sha=release_sha,
                    group=f"{act.get('canonical_id')}|{article.get('eId')}|entry-conflict|{stated.isoformat()}",
                )
            )
        missing = None if _OTHER_ACT.search(sentence) else _missing_entry_article(act, sentence)
        if missing is not None:
            rows.append(
                _make(
                    act,
                    article,
                    TaxonomyClass.entry_into_force,
                    ReferenceStatus.missing,
                    quote=sentence[:300],
                    proof=(
                        f"The entry clause cites artigo {missing}.º, which this act does not store. "
                        f"As-of {as_of.isoformat()}."
                    ),
                    release_sha=release_sha,
                    group=f"{act.get('canonical_id')}|{article.get('eId')}|entry-missing|{missing}",
                )
            )
    return rows


def _entry_stated_date(sentence: str):
    """A calendar date that states entry into force.

    A date after ``vigora``, ``aplica-se``, ``a partir`` or ``efeitos`` is the
    end of a period or the start of effects, not the entry day.
    """
    for match in re.finditer(
        r"(\d{1,2}\s+de\s+[A-Za-zçÇ]+\s+de\s+\d{4})",
        sentence,
        re.IGNORECASE,
    ):
        before = sentence[max(0, match.start() - 50) : match.start()]
        if _NOT_ENTRY_DATE.search(before):
            continue
        entry_at = sentence.lower().rfind("entra em vigor", 0, match.start())
        if entry_at < 0 or match.start() - entry_at > 90:
            continue
        parsed = parse_pt_date(match.group(1))
        if parsed is not None:
            return parsed
    return None


def _entry_gap_is_about_this_publication(article, stated, publication) -> bool:
    """A consolidated annex often repeats the original act's entry article.

    A gap of more than a year, in an annex, is that recital. The decree's own
    article, and a gap of at most 366 days, are checked against this publication.
    """
    gap = (publication - stated).days
    if gap <= 366:
        return True
    eid = str(article.get("eId") or "")
    return eid.startswith("dec__")


def _inside_inserted_wording(text: str, sentence: str) -> bool:
    """An entry clause inside ``passa a ter a seguinte redação`` belongs to the amended act."""
    at = text.find(sentence)
    head = text[:at] if at > 0 else ""
    entry_at = sentence.lower().find("entra em vigor")
    if entry_at > 0:
        head = f"{head} {sentence[:entry_at]}"
    return _INSERTED.search(head) is not None


def _missing_entry_article(act, sentence: str) -> str | None:
    stored = {
        str(item.get("number"))
        for item in act.get("articles") or []
        if str(item.get("number") or "").isdigit()
    }
    for match in _ARTICLE.finditer(sentence):
        number = match.group(1)
        if number not in stored:
            return number
    return None


def _spent_row(act, article, text, release_sha, as_of) -> AuditFinding | None:
    epigraph = str(article.get("epigrafe") or "")
    transitional = _TRANSITIONAL.search(text) is not None or _TRANSITIONAL.search(epigraph) is not None
    ebf = _EBF.search(text) is not None or _EBF.search(str(act.get("title") or "")) is not None
    until = _UNTIL.search(text)
    around = text[max(0, until.start() - 40) : until.end() + 40] if until else ""
    if until and not _RECURRING.search(until.group(0)) and not _RECURRING.search(around):
        end = parse_pt_date(until.group(1))
        window = text[max(0, until.start() - 180) : until.end() + 40]
        if (
            end is not None
            and period_expired(end, as_of)
            and (transitional or _TRANSITIONAL.search(window))
            and _spent_date_is_operative(text, until.start(), epigraph)
        ):
            return _spent(
                act, article, until.group(0), release_sha, as_of,
                f"The transitional period ends on {end.isoformat()}, before the corpus as-of date {as_of.isoformat()}. "
                "The article is still in the consolidated text. It may still govern old cases.",
                end.isoformat(),
            )
    years = _YEARS.search(text)
    if years and (transitional or ebf):
        count = 5 if years.group(1).lower() == "cinco" else int(years.group(1))
        start = parse_pt_date(_FROM.search(text).group(1)) if _FROM.search(text) else None
        if start is None:
            return None
        end = add_years(start, count)
        if period_expired(end, as_of):
            return _spent(
                act, article, years.group(0), release_sha, as_of,
                f"A {count}-year period counted from {start.isoformat()} ended on {end.isoformat()}, "
                f"before the corpus as-of date {as_of.isoformat()}. "
                "EBF article 3.º is the five-year caducidade of a benefit where that rule applies. "
                "The row is a candidate: the benefit may have been renewed.",
                end.isoformat(),
            )
    return None


def _spent_date_is_operative(text: str, at: int, epigraph: str = "") -> bool:
    """A past date counts only in an operative transitional rule.

    Quoted amending text, a repeal list, and a budget or annex table are not
    that rule, even when the word transitório appears nearby.
    """
    sentence = _sentence_at(text, at)
    # A budget article that rewrites another act can mention a past cutoff.
    # That cutoff is not this article's transitional rule unless the sentence
    # itself, or the epigraph, is the transitional rule.
    if _INSERTED.search(text) and not _TRANSITIONAL.search(sentence) and not _TRANSITIONAL.search(epigraph):
        return False
    opened = text.rfind("«", 0, at)
    if opened != -1 and text.find("»", opened, at) == -1:
        return False
    head = text[:at]
    if _INSERTED.search(head) and "»" not in head[head.lower().rfind("passa") :]:
        return False
    # The repeal formula often opens the article; the date sits later in the list.
    if _REPEAL_LIST.search(text[: at + 40]):
        return False
    window = text[max(0, at - 280) : at + 80]
    if _TABLE.search(window) or _TABLE.search(text[:200]) or _table_lines(text, at):
        return False
    return True


def _sentence_at(text: str, at: int) -> str:
    start = max(text.rfind(".", 0, at), text.rfind("\n", 0, at)) + 1
    end_dot = text.find(".", at)
    end_nl = text.find("\n", at)
    ends = [item for item in (end_dot, end_nl) if item != -1]
    end = min(ends) if ends else len(text)
    return text[start:end]


def _table_lines(text: str, at: int) -> bool:
    """Several short lines of figures around the date, as in a budget annex."""
    start = text.rfind("\n", 0, at)
    line_start = 0 if start < 0 else start + 1
    lines = text[line_start : at + 120].splitlines()[:4]
    numeric = 0
    for line in lines:
        digits = sum(char.isdigit() for char in line)
        if digits >= 6 and digits >= len(line.strip()) // 3:
            numeric += 1
    return numeric >= 2


def _spent(act, article, quote, release_sha, as_of, proof, stamp) -> AuditFinding:
    return _make(
        act,
        article,
        TaxonomyClass.spent_transitional,
        None,
        quote=quote[:300],
        proof=proof,
        release_sha=release_sha,
        group=f"{act.get('canonical_id')}|{article.get('eId')}|spent|{stamp}",
    )


def _publication(act) -> date | None:
    raw = act.get("publication_date")
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str) and len(raw) >= 10:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None


def _make(act, article, taxonomy, reference_status, *, quote, proof, release_sha, group) -> AuditFinding:
    return AuditFinding(
        id=finding_id(
            "temporal",
            str(act.get("canonical_id") or ""),
            str(article.get("eId") or ""),
            group,
            taxonomy.value,
        ),
        detector="temporal",
        status=FindingStatus.candidate,
        canonical_id=str(act.get("canonical_id")),
        eId=article.get("eId"),
        quote=quote,
        taxonomy_class=taxonomy,
        reference_status=reference_status,
        group_key=group,
        evidence=evidence(
            quote=quote,
            source_text=str(article.get("text") or ""),
            dre_url=str(act.get("source_url") or ""),
            absence_proof=proof,
        ),
        corpus_release_sha256=release_sha,
        disclaimer=DISCLAIMER,
    )
