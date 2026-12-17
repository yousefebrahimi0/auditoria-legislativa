"""Statute abbreviations used in Portuguese citations.

A sigla is mapped to one canonical id only when the corpus and the curated
list agree on a single act. Two acts, or a curated title that is not the act
whose designation ends with that sigla, stay unresolved. An unresolved sigla
is still a statute name: the detector must not check it against the citing act.

The curated list is the forms that the Phase 4a precision review missed, plus
the codes those citations abbreviate. Title matching uses the same particle
fold as the citation index (``de`` / ``do`` / ``da``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from legiaudit.citations.extract import _title_forms

# (sigla, title keys that mean this statute). A key matches a stored title when
# the title equals the key or continues with a space. ``codigo civil`` does not
# match ``codigo de processo civil``.
CURATED: dict[str, tuple[str, ...]] = {
    "EBF": ("estatuto de beneficios fiscais",),
    "LPCJP": (
        "lei de protecao de criancas e jovens em perigo",
        "lei de proteccao de criancas e jovens em perigo",
    ),
    "CCP": ("codigo de contratos publicos",),
    "ETAF": ("estatuto de tribunais administrativos e fiscais",),
    "CIRS": ("codigo de irs", "codigo de imposto sobre o rendimento das pessoas singulares"),
    "CIRC": (
        "codigo de imposto sobre o rendimento das pessoas coletivas",
        "codigo de imposto sobre o rendimento das pessoas colectivas",
    ),
    "CIVA": ("codigo de iva", "codigo de imposto sobre o valor acrescentado"),
    "CPA": ("codigo de procedimento administrativo",),
    "CPTA": ("codigo de processo nos tribunais administrativos",),
    "CPP": ("codigo de processo penal",),
    "CPC": ("codigo de processo civil",),
    "CC": ("codigo civil",),
    "CP": ("codigo penal",),
    "CT": ("codigo de trabalho",),
    "CRP": ("constituicao da republica portuguesa",),
    "LGT": ("lei geral tributaria",),
    "RGIT": (
        "regime geral das infraccoes tributarias",
        "regime geral das infracoes tributarias",
    ),
    "RGICSF": ("regime geral das instituicoes de credito e sociedades financeiras",),
    "LGTFP": ("lei geral de trabalho em funcoes publicas",),
    "LTFP": ("lei geral de trabalho em funcoes publicas",),
}

_SIGLA = re.compile(r"(?:[-–—]|[(])\s*([A-ZÁÉÍÓÚ]{2,8})\s*\)?\s*$")


@dataclass(frozen=True)
class AbbreviationIndex:
    """``resolved`` is sigla → canonical id. ``known`` includes unresolved siglas."""

    resolved: dict[str, str]
    known: frozenset[str]

    def find(self, text: str) -> str | None:
        """The sigla in ``text``, longest first, as a whole token."""
        if not text or not self.known:
            return None
        for sigla in sorted(self.known, key=len, reverse=True):
            if re.search(rf"(?<![A-Za-zÀ-ÿ]){re.escape(sigla)}(?![A-Za-zÀ-ÿ])", text):
                return sigla
        return None


def build_abbreviation_index(acts: list) -> AbbreviationIndex:
    harvested: dict[str, set[str]] = {}
    titles_of: dict[str, set[str]] = {}
    for act in acts:
        canonical = str(getattr(act, "canonical_id", "") or "")
        if not canonical:
            continue
        titles_of[canonical] = set(_title_forms(act))
        for value in (
            getattr(act, "designacao", None),
            getattr(act, "approved_title", None),
            getattr(act, "title", None),
        ):
            match = _SIGLA.search(value or "")
            if match:
                harvested.setdefault(match.group(1), set()).add(canonical)
    resolved: dict[str, str] = {}
    known: set[str] = set(CURATED) | set(harvested)
    for sigla in known:
        chosen = _choose(sigla, harvested.get(sigla, set()), titles_of)
        if chosen:
            resolved[sigla] = chosen
    return AbbreviationIndex(resolved=resolved, known=frozenset(known))


def _choose(sigla: str, harvested: set[str], titles_of: dict[str, set[str]]) -> str | None:
    curated_ids = set()
    for needle in CURATED.get(sigla, ()):
        for canonical, titles in titles_of.items():
            if any(title == needle or title.startswith(needle + " ") for title in titles):
                curated_ids.add(canonical)
    if curated_ids and harvested and curated_ids != harvested:
        return None
    if len(curated_ids) == 1 and (not harvested or harvested == curated_ids):
        return next(iter(curated_ids))
    if len(harvested) == 1 and not curated_ids:
        return next(iter(harvested))
    return None
