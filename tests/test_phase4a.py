"""Phase 4a rules and detectors. Synthetic acts only. The frozen benchmark is not read."""

import json
from datetime import UTC, date, datetime

from legiaudit.citations.bodies import choose_numbering_body
from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.detect.broken import broken_reference_findings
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
    citing.articles[2].text = "É revogado o artigo 99.º."
    citing.articles[3].text = "Aplica-se o artigo 99.º e o artigo 2.º."
    citing.articles[2].numbers_split = False
    citing.articles[3].numbers_split = False
    refs = extract_references(citing, index)
    payload = citing.model_dump(mode="json")
    found = broken_reference_findings(payload, refs, [], "abc")
    quotes = [item.quote for item in found]
    assert any("artigo 99" in quote for quote in quotes)
    assert not any(item.evidence.source_text.startswith("É revogado") for item in found)
    assert any(item.reference_status.value == "repealed" and "artigo 2" in item.quote for item in found)
    assert all(item.status.value == "candidate" for item in found)
    assert all("not lawyer-reviewed" in item.disclaimer for item in found)

    numbering = numbering_findings(payload, "abc")
    faults = [item.group_key.rsplit("|", 1)[-1] for item in numbering]
    assert "gap:3" in faults
    assert "gap:2" not in faults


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
