"""Phase 4a rules and detectors. Synthetic acts only. The frozen benchmark is not read."""

import json
from datetime import UTC, date, datetime

from legiaudit.citations.bodies import choose_numbering_body
from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.detect.broken import broken_reference_findings
from legiaudit.detect.common import finding_id
from legiaudit.detect.numbering import numbering_findings
from legiaudit.detect.numbering_rules import alinea_faults, article_faults, number_faults
from legiaudit.model.types import ReferenceStatus
from legiaudit.normalize.dre_tree import build_act
from legiaudit.paths import repo_root


def _row(number, suffix="", revoked=False):
    return {"number": str(number), "suffix": suffix, "revoked": revoked}


def test_committed_lean_rows_match_the_python_faults():
    path = repo_root() / "lean" / "numbering-bodies.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["release_sha256"]
    assert len(payload["bodies"]) >= 8
    for body in payload["bodies"]:
        rows = [{"number": str(row["n"]), "suffix": row["suf"], "revoked": row["rev"]} for row in body["rows"]]
        assert article_faults(rows) == body["faults"]
        assert len(rows) <= 25


def test_revoked_article_is_not_a_numbering_gap():
    rows = [_row(1), _row(2, revoked=True), _row(3)]
    assert article_faults(rows) == []


def test_numeric_gap_duplicate_order_and_suffix():
    assert article_faults([_row(1), _row(2), _row(4)]) == ["gap:3"]
    assert article_faults([_row(6), _row(7), _row(9)]) == ["gap:8"]
    assert article_faults([_row(6), _row(7)]) == []
    assert article_faults([_row(6), _row(8)], occupied_elsewhere={7}) == []
    assert "duplicate:2" in article_faults([_row(1), _row(2), _row(2)])
    assert "order:2" in article_faults([_row(1), _row(3), _row(2)])
    assert article_faults([_row(1), _row(1, "A"), _row(1, "C")]) == ["suffix-skip:1-B"]
    assert article_faults([_row(77, "C"), _row(77, "D"), _row(77, "E"), _row(77, "F"), _row(77, "G")]) == []
    assert article_faults([_row(20, "E")]) == []
    assert article_faults([_row(13, "F"), _row(13, "G")]) == []
    assert article_faults([_row(23, "B")]) == []
    assert article_faults([_row(23, "B"), _row(23, "C")]) == []
    assert article_faults([_row(5, "B"), _row(5, "D")]) == ["suffix-skip:5-C"]
    assert article_faults([_row(1, "C"), _row(1, "E")]) == ["suffix-skip:1-D"]
    assert article_faults([_row(153, letter) for letter in "ABCDEFGHIJL"]) == []
    assert article_faults([_row(1, "A"), _row(2)]) == []
    assert article_faults([_row(1), _row(1, "AB")]) == []
    assert "suffix-malformed:1-A1" in article_faults([_row(1), _row(1, "A1")])


def test_split_numbers_and_line_alineas():
    assert number_faults(["1", "2", "4"]) == ["numero-gap:3"]
    assert number_faults(["2", "3"]) == []
    assert number_faults([]) == []
    assert alinea_faults("a) um\nb) dois\nc) três") == []
    assert alinea_faults("a) um\nc) três") == ["alinea-skip:b"]
    assert alinea_faults("ver alíneas a) a d) do artigo 1.º") == []
    assert alinea_faults("b) continua noutro número") == []
    assert alinea_faults("a) um\ni) primeiro\nii) segundo\nb) dois") == []
    assert alinea_faults("a) um\nb) dois\ni) sub\niii) salta o ii") == []
    assert alinea_faults("a) um\ni) sub\nc) salta o b") == ["alinea-skip:b"]
    assert alinea_faults("\n".join(f"{ch}) item" for ch in "abcdefghijl")) == []
    assert alinea_faults("\n".join(f"{ch}) item" for ch in "abcdefghijklmnopqrstuvxz")) == []
    assert alinea_faults("a) um\nc) três\ne) cinco") == ["alinea-skip:b"]
    assert alinea_faults("a) um\nArtigo 2.º\na) outro") == []
    assert alinea_faults("a) um\n2 - Outro número\na) recomeça") == []
    assert alinea_faults("d) fármacos;e) fisioterapia\nf) consulta") == []
    assert alinea_faults("a) De despachos de mero expediente;\nb De decisões que ordenam actos.") == []
    assert alinea_faults(
        "a) O Decreto n.º 1;\no Decreto n.º 2;\nb) As leis gerais."
    ) == []
    nested = "\n".join(
        [
            "a) Destinados a:",
            "i) Conter gases:",
            "I) PS igual ou menor que 2 bar;",
            "II) PS vezes V igual ou menor que 1000;",
            "ii) Conter líquidos;",
            "b) Os geradores de vapor.",
        ]
    )
    assert alinea_faults(nested) == []
    assert alinea_faults(
        "a) A comercialização em violação b) A comercialização de semente;\nc) Outra infração."
    ) == []
    stripped = "\n".join(
        ["É proibida a venda:", "a) No anexo ii, sem prejuízo do disposto na alínea i);"]
        + [f"{ch}) Item." for ch in "bcdefgh"]
        + [") Nos números de ordem 1136;", "j) Nos números de ordem 3."]
    )
    assert alinea_faults(stripped) == []
    # ``l)`` and ``x)`` after a roman sublist are the next alínea, not roman numerals.
    after_l = "\n".join(
        [f"{ch}) item" for ch in "abcdefghij"]
        + ["i) sub", "ii) sub", "l) item", "m) item"]
    )
    assert alinea_faults(after_l) == []
    after_x = "\n".join(
        [f"{ch}) item" for ch in "abcdefghijklmnopqrstuv"]
        + ["i) sub", "ii) sub", "x) item", "z) item"]
    )
    assert alinea_faults(after_x) == []
    assert alinea_faults("a) um\nb) dois\nc) três\nd) quatro\ne) cinco\nf ) seis\ng) sete") == []
    assert alinea_faults("\n".join(f"{ch}) item" for ch in "abcdefghijkl")) == []
    nested_letters = "\n".join(
        [f"{ch}) item" for ch in "abcdefghijklm"]
        + ["a) nested", "b) nested", "i) roman", "n) outer", "o) outer"]
    )
    assert alinea_faults(nested_letters) == []
    # ``l)`` inside an open roman sublist is roman 50, not a reason to skip ``b``.
    roman_fifty = "\n".join(
        ["a) Quanto às convenções:", "i) uma;", "xlix) quarenta e nove;", "l) cinquenta;", "b) seguinte;"]
    )
    assert alinea_faults(roman_fifty) == []
    assert alinea_faults("a) um\ni) sub\nl) cinquenta\nc) três") == ["alinea-skip:b"]


def test_body_cues_do_not_fall_through():
    class Body:
        def __init__(self, body_id, title):
            self.id = body_id
            self.title = title

    class Act:
        numbering_bodies = [Body("dec", "Decreto"), Body("anx_2", "Anexo II")]

    both = [{"dec", "anx_2"}]
    assert choose_numbering_body(Act(), "dec", both, "do regime aprovado como anexo ii") == "anx_2"
    assert choose_numbering_body(Act(), "anx_2", both, "daquele diploma") is None
    assert choose_numbering_body(Act(), "anx_2", both, "nos termos seguintes") == "anx_2"
    assert choose_numbering_body(Act(), "dec", both, "do presente diploma") == "dec"
    assert choose_numbering_body(Act(), "dec", [{"anx_2"}, {"dec"}], "") is None


def test_letter_list_range_and_suffixed_end_and_repealed_number():
    citing, other = _pair()
    index = CorpusIndex.from_acts([citing, other])
    citing.articles[0].text = (
        "Nos termos do artigo 11.º e seguintes do Decreto-Lei n.º 64/2007, "
        "e das alíneas a) a d), h) e i) do n.º 1 do artigo 9.º, "
        "e dos artigos 30.º a 33.º-A."
    )
    refs = extract_references(citing, index)
    following = _by_raw(refs, "artigo 11.º")
    assert following.raw == "artigo 11.º"
    assert following.structure.target_act == other.canonical_id
    assert following.status is ReferenceStatus.resolved

    letters = _by_raw(refs, "alíneas a) a d), h) e i) do n.º 1 do artigo 9.º")
    groups = [(item.alinea, item.alinea_end) for item in letters.structure.selectors]
    assert groups == [("a", "d"), ("h", None), ("i", None)]

    ranged = _by_raw(refs, "artigos 30.º a 33.º-A")
    assert ranged.structure.selectors[0].article == "30"
    assert ranged.structure.selectors[0].article_end == "33-A"

    mixed = extract_references(citing, index)
    # The mixed list is scored on its own sentence so the range is not swallowed.
    citing.articles[0].text = "Aplicam-se os artigos 18.º a 25.º, 36.º e 37.º."
    mixed = extract_references(citing, index)
    listed = _by_raw(mixed, "artigos 18.º a 25.º, 36.º e 37.º")
    assert [ (item.article, item.article_end) for item in listed.structure.selectors ] == [
        ("18", "25"),
        ("36", None),
        ("37", None),
    ]

    citing.articles[0].text = "Aplica-se o artigo 1021.º do Código Civil."
    outside = extract_references(citing, index)
    _by_raw(outside, "artigo 1021.º")
    payload = citing.model_dump(mode="json")
    assert not any("1021" in item.quote for item in broken_reference_findings(payload, outside, [], "abc"))

    citing.articles[0].text = (
        "Nos termos do artigo 11.º e seguintes do Decreto-Lei n.º 64/2007, "
        "e das alíneas a) a d), h) e i) do n.º 1 do artigo 9.º, "
        "e dos artigos 30.º a 33.º-A."
    )
    refs = extract_references(citing, index)
    repealed = _by_raw(refs, "número anterior")
    assert repealed.structure.relative == "previous_number"
    assert repealed.status is ReferenceStatus.resolved
    assert repealed.source_repealed is True


def test_detectors_skip_false_alarms_and_keep_real_gaps():
    citing, _other = _pair()
    index = CorpusIndex.from_acts([citing])
    citing.articles[2].text = "É revogado o artigo 8.º."
    citing.articles[3].text = "Aplica-se o artigo 8.º e o artigo 2.º."
    citing.articles[2].numbers_split = False
    citing.articles[3].numbers_split = False
    refs = extract_references(citing, index)
    payload = citing.model_dump(mode="json")
    found = broken_reference_findings(payload, refs, [], "abc")
    quotes = [item.quote for item in found]
    assert any("artigo 8" in quote for quote in quotes)
    assert not any(item.evidence.source_text.startswith("É revogado") for item in found)
    assert any(item.reference_status.value == "repealed" and "artigo 2" in item.quote for item in found)
    assert all(item.status.value == "candidate" for item in found)
    assert all("not lawyer-reviewed" in item.disclaimer for item in found)

    numbering = numbering_findings(payload, "abc")
    faults = [item.group_key.rsplit("|", 1)[-1] for item in numbering]
    assert "gap:3" in faults
    assert "gap:2" not in faults


def test_a_later_sigla_does_not_become_the_citation_target():
    from legiaudit.citations.abbreviations import AbbreviationIndex
    from legiaudit.detect.foreign import SKIP, foreign_act

    text = "constantes do artigo 1376.º do Código Civil e da unidade, do RJUE."
    start = text.index("artigo")
    end = start + len("artigo 1376.º")
    decision = foreign_act(
        citing_id="eli/dec-lei/72/2023/p",
        target="eli/dec-lei/72/2023/p",
        span=text[start:end],
        prefix=text[:start],
        following=text[end:],
        index=None,
        abbreviations=AbbreviationIndex(
            resolved={"RJUE": "eli/dec-lei/555/1999/p"},
            known=frozenset({"RJUE"}),
        ),
        catalogue={"eli/dec-lei/555/1999/p": []},
    )
    assert decision != "eli/dec-lei/555/1999/p"
    assert decision == SKIP


def test_finding_id_uses_detector_act_eid_span_and_target():
    first = finding_id("broken_reference", "eli/a", "art_1", "0:12", "eli/b|art:5|suf:")
    same = finding_id("broken_reference", "eli/a", "art_1", "0:12", "eli/b|art:5|suf:")
    other_target = finding_id("broken_reference", "eli/a", "art_1", "0:12", "eli/b|art:6|suf:")
    assert first == same
    assert first != other_target
    assert len(first) == 20


def test_duplicate_citations_collapse_and_glued_numbers_are_present():
    text = "Aplica-se o n.º 2 do artigo 14.º."
    article = {
        "eId": "n1",
        "body_id": "anx",
        "number": "14",
        "suffix": None,
        "state": "in_force",
        "text": "",
        "epigrafe": "",
        "numbers_split": True,
        "numbers": [
            {
                "number": "1",
                "eId": "n1",
                "text": "Qualquer interessado pode pedir.2 - O interessado pode requerer o resto.",
            }
        ],
    }
    ref = {
        "note": None,
        "source_repealed": False,
        "status": "resolved",
        "raw": "n.º 2 do artigo 14.º",
        "start": text.index("n.º"),
        "end": text.index("n.º") + len("n.º 2 do artigo 14.º"),
        "source_eId": "n1",
        "structure": {
            "target_act": "this",
            "numbering_body": "anx",
            "selectors": [{"article": "14", "number": "2"}],
        },
    }
    act = {"canonical_id": "eli/dec-lei/1/2020/p", "source_url": "https://example.test/act", "articles": [article]}
    article["text"] = text
    assert broken_reference_findings(act, [ref, dict(ref)], [], "abc") == []

    article["numbers"][0]["text"] = "Só o n.º 1 foi publicado."
    found = broken_reference_findings(act, [ref, dict(ref)], [], "abc")
    assert len(found) == 1
    assert found[0].id == finding_id(
        "broken_reference",
        act["canonical_id"],
        "n1",
        f"{ref['start']}:{ref['end']}",
        found[0].group_key,
    )
    assert found[0].taxonomy_class.value == "enacted_reference_defect_candidate"


def test_other_statute_and_amending_formula_are_not_operative_defects():
    text = "Os artigos 12.º passam a ter a seguinte redação: «Artigo 12.º Novo.»"
    start = text.index("artigos")
    end = start + len("artigos 12.º")
    ref = {
        "note": None,
        "source_repealed": False,
        "status": "missing",
        "raw": "artigos 12.º",
        "start": start,
        "end": end,
        "source_eId": "a1",
        "structure": {
            "target_act": "eli/dec-lei/20-a/2023/p",
            "numbering_body": None,
            "selectors": [{"article": "12"}],
        },
    }
    act = {
        "canonical_id": "eli/dec-lei/165/2026/p",
        "source_url": "https://example.test/act",
        "articles": [{"eId": "a1", "body_id": "dec", "number": "1", "suffix": None, "state": "in_force", "text": text}],
    }
    catalogue = {"eli/dec-lei/20-a/2023/p": []}
    found = broken_reference_findings(act, [ref], [], "abc", catalogue)
    assert len(found) == 1
    assert found[0].taxonomy_class.value == "amending_formula"

    sentence = "Aplica-se o artigo 58.º da LPCJP."
    abbrev = {
        "note": None,
        "source_repealed": False,
        "status": "missing",
        "raw": "artigo 58.º",
        "start": sentence.index("artigo 58.º"),
        "end": sentence.index("artigo 58.º") + len("artigo 58.º"),
        "source_eId": "a1",
        "structure": {"target_act": "this", "numbering_body": None, "selectors": [{"article": "58"}]},
    }
    act["articles"][0]["text"] = sentence
    assert broken_reference_findings(act, [abbrev], [], "abc") == []

    sentence = "Revê os n.os 4 e 6 do artigo 73.º, todos da Lei n.º 64-A/2008."
    listed = dict(abbrev)
    listed["raw"] = "n.os 4 e 6 do artigo 73.º"
    listed["start"] = sentence.index(listed["raw"])
    listed["end"] = listed["start"] + len(listed["raw"])
    act["articles"][0]["text"] = sentence
    assert broken_reference_findings(act, [listed], [], "abc") == []


def test_negative_self_reference_set_emits_no_finding():
    """Development set from the Phase 4a reviews. Not a score gate."""
    path = repo_root() / "benchmark" / "heldout" / "negative-selfref.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) >= 15
    citing, _other = _pair()
    index = CorpusIndex.from_acts([citing])
    for row in rows:
        citing.articles[0].text = row["text"]
        citing.articles[0].numbers_split = False
        citing.articles[0].numbers = []
        refs = extract_references(citing, index)
        found = broken_reference_findings(citing.model_dump(mode="json"), refs, [], "abc", {}, index)
        assert found == [], row["id"]


def test_phase4a2_false_alarms_are_not_enacted_candidates():
    """The seven miss patterns from the Phase 4a.2 sample."""
    act = _build(
        [
            _fragment("1", None, "Artigo 1.º", "Texto.", index=0),
            _fragment(
                "11",
                None,
                "Artigo 11.º",
                "aplicando-se o disposto na alínea c) do n.º 1 do artigo 20.º daquela lei orgânica.",
                index=1,
            ),
            _fragment("20", None, "Artigo 20.º", "1 - a) um.\nb) dois.", index=2),
            _fragment(
                "12",
                None,
                "Artigo 12.º",
                "incumbe o disposto nas alíneas d) e e) do n.º 5 do artigo 7.º da Portaria.",
                index=3,
            ),
            _fragment("7", None, "Artigo 7.º", "1 - a) um.\n5 - a) um.\nb) dois.\nc) três.", index=4),
            _fragment(
                "13",
                None,
                "Artigo 13.º",
                "As autorizações referidas no artigo 27.º do regulamento.",
                index=5,
            ),
            _fragment("1091", None, "Artigo 1091.º", "Regra de remissão.", index=6),
            _fragment(
                "1091b",
                None,
                "Artigo 14.º",
                "É aplicável o disposto nos artigos 416.º a 418.º e 1410.º",
                index=7,
            ),
            _fragment(
                "15",
                None,
                "Artigo 15.º",
                "Os artigos 213.º, 214.º e 220.º passam a constituir os artigos 210.º, 211.º e 216.º",
                index=8,
            ),
            _fragment(
                "16",
                None,
                "Artigo 16.º",
                "São ainda revogados o artigo 9.º e o artigo 30.º.",
                index=9,
            ),
            _fragment(
                "138d",
                None,
                "Artigo 138.º-D",
                "sujeita às restrições previstas no n.º 3 do artigo 138.º-AA.",
                index=10,
            ),
            _fragment("138a", None, "Artigo 138.º-A", "1 - Só o primeiro.", index=11),
            _fragment(
                "138aa",
                None,
                "Artigo 138.º-AA",
                "1 - Um.\n2 - Dois.\n3 - Três.",
                index=12,
            ),
        ],
        "eli/lei/6/2006/p",
        "lei",
        "6/2006",
        2006,
        "lei",
        "Lei de teste",
    )
    index = CorpusIndex.from_acts([act])
    refs = extract_references(act, index)
    found = broken_reference_findings(act.model_dump(mode="json"), refs, [], "abc", {}, index)
    enacted = [item for item in found if item.taxonomy_class.value == "enacted_reference_defect_candidate"]
    assert enacted == []
    amending = [item for item in found if item.taxonomy_class.value == "amending_formula"]
    blob = " ".join(item.evidence.source_text for item in amending)
    assert "revogados" in blob
    assert "constituir" in blob


def test_explicit_self_reference_is_still_checked():
    citing, _other = _pair()
    index = CorpusIndex.from_acts([citing])
    citing.articles[0].text = "Aplica-se o artigo 99.º do presente decreto-lei e o artigo 98.º deste diploma."
    refs = extract_references(citing, index)
    found = broken_reference_findings(citing.model_dump(mode="json"), refs, [], "abc", {}, index)
    quotes = " ".join(item.quote for item in found)
    assert "99" in quotes
    assert "98" in quotes


def test_consolidation_gap_is_not_an_enacted_candidate():
    text = "O apoio depende do artigo 5.º."
    ref = {
        "note": None,
        "source_repealed": False,
        "status": "missing",
        "raw": "artigo 5.º",
        "start": text.index("artigo"),
        "end": text.index("artigo") + len("artigo 5.º"),
        "source_eId": "a1",
        "structure": {"target_act": "this", "numbering_body": None, "selectors": [{"article": "5"}]},
    }
    act = {
        "canonical_id": "eli/dec-lei/127/2012/p",
        "source_url": "https://example.test/act",
        "articles": [
            {"eId": "a1", "body_id": "dec", "number": "3", "suffix": None, "state": "in_force", "text": text}
        ],
        "numbering_bodies": [{"id": "dec", "title": "Decreto"}],
    }
    relations = [
        {
            "id": "r1",
            "type": "amends",
            "target_canonical_id": act["canonical_id"],
            "affected_label": "Artigo 5.º",
        }
    ]
    found = broken_reference_findings(act, [ref], relations, "abc")
    assert len(found) == 1
    assert found[0].taxonomy_class.value == "consolidation_slip"

    ranged = dict(relations[0])
    ranged["affected_label"] = "artigos 4.º a 8.º"
    ranged_found = broken_reference_findings(act, [ref], [ranged], "abc")
    assert ranged_found[0].taxonomy_class.value == "consolidation_slip"


def _by_raw(refs, raw):
    return next(ref for ref in refs if ref.raw == raw)


def _fragment(fragment_id, parent, name, text, estado="6", index=0, anexo=False):
    return {
        "ConsolidacaoFragmento": {
            "Id": fragment_id,
            "PaiId": parent,
            "Name": name,
            "IndexOrdem": index,
            "IsAnexo": anexo,
            "Epigrafe": "",
        },
        "FragmentoVersao": {
            "Texto": text,
            "Epigrafe": "",
            "VersaoEstadoId": estado,
            "DataEntradaVigor": "1900-01-01T00:00:00",
            "Tituo": name,
        },
        "AlteracoesList": {"List": []},
        "Nota": {"List": []},
    }


def _build(items, canonical, eli_type, number, year, tipo, designacao):
    bundle = {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {
                    "ConteudoTitle": designacao,
                    "Designacao": designacao,
                    "ELI": f"https://data.dre.pt/eli/{eli_type}/{number.split('/')[0]}/{year}/p/cons/20240101/pt/html",
                    "DiplomaConsolidacaoEstadoId": "4",
                },
                "DiplomaLegis": {
                    "Id": "1",
                    "Numero": number,
                    "Sumario": designacao,
                    "Emissor": "Assembleia da República",
                    "DataPublicacao": f"{year}-05-05T00:00:00Z",
                },
                "Serie": {"Nome": "I"},
            }
        },
        "tree": {"LegConsBase": {"List": items}, "DataUltimaConsolidada": "2024-01-01"},
        "key": f"{year}-1",
        "year": year,
        "frag_id": "1",
        "tipo": tipo,
        "page_url": f"https://diariodarepublica.pt/dr/legislacao-consolidada/{tipo}/{year}-1",
        "version_token": "tok",
        "fetched_at": datetime(2026, 12, 17, tzinfo=UTC).isoformat(),
    }
    return build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id=canonical,
        eli=canonical,
        eli_url=bundle["diploma"]["ConsolidadaConteudoDetalhe"]["DiplomaFrag"]["ELI"],
        eli_type=eli_type,
        region="p",
        sitemap_lastmod=date(2026, 12, 17),
    )


def _pair():
    """A repealed citing article and a small target decree with artigo 11.º in force."""
    citing = _build(
        [
            _fragment("1", None, "Artigo 1.º", "Texto inicial.", index=0),
            _fragment("2", None, "Artigo 2.º", "(Revogado.)", estado="4", index=1),
            _fragment("4", None, "Artigo 4.º", "Cláusula.", index=2),
            _fragment("5", None, "Artigo 5.º", "Remissões.", index=3),
            _fragment(
                "6",
                None,
                "Artigo 6.º",
                "1 - Primeiro número.\n2 - O número anterior mantém-se.",
                estado="4",
                index=4,
            ),
        ],
        "eli/dec-lei/1/2020/p",
        "dec-lei",
        "1/2020",
        2020,
        "decreto-lei",
        "Diploma de teste",
    )
    other = _build(
        [
            _fragment("11", None, "Artigo 11.º", "1 - Vigente.", index=0, anexo=True),
            _fragment("30", None, "Artigo 30.º", "1 - Trinta.", index=1, anexo=True),
            _fragment("33a", None, "Artigo 33.º-A", "1 - Trinta e três A.", index=2, anexo=True),
            _fragment(
                "9",
                None,
                "Artigo 9.º",
                "1 - a) Um.\nb) Dois.\nc) Três.\nd) Quatro.\nh) Oito.\ni) Nove.",
                index=3,
                anexo=True,
            ),
        ],
        "eli/dec-lei/64/2007/p",
        "dec-lei",
        "64/2007",
        2007,
        "decreto-lei",
        "Decreto-Lei de teste",
    )
    return citing, other
