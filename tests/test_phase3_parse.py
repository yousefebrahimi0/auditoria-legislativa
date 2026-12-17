"""Article tree, PT-PT citation forms and relation resolution.

These cases are synthetic. They are not drawn from benchmark/citations.jsonl.
"""

from datetime import UTC, date, datetime

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.model.types import ReferenceStatus
from legiaudit.normalize.dre_tree import build_act, division_eid_base
from legiaudit.parse.resolve import apply_pending_repeal, future_changes, resolve_relation_source
from legiaudit.parse.subset import in_ci_subset
from legiaudit.parse.tree import article_tree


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


def _act(items, *, canonical, eli_type, number, year, region, tipo, designacao, frag_id="1"):
    bundle = {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {
                    "ConteudoTitle": designacao,
                    "Designacao": designacao,
                    "ELI": f"https://data.dre.pt/eli/{eli_type}/{number.split('/')[0]}/{year}/{region}/cons/20240101/pt/html",
                    "DiplomaConsolidacaoEstadoId": "4",
                },
                "DiplomaLegis": {
                    "Id": frag_id,
                    "Numero": number,
                    "Sumario": designacao,
                    "Emissor": "Assembleia da República",
                    "DataPublicacao": f"{year}-05-05T00:00:00Z",
                },
                "Serie": {"Nome": "I"},
            }
        },
        "tree": {"LegConsBase": {"List": items}, "DataUltimaConsolidada": "2024-01-01"},
        "key": f"{year}-{frag_id}",
        "year": year,
        "frag_id": frag_id,
        "tipo": tipo,
        "page_url": f"https://diariodarepublica.pt/dr/legislacao-consolidada/{tipo}/{year}-{frag_id}",
        "version_token": "tok",
        "fetched_at": datetime(2026, 12, 17, tzinfo=UTC).isoformat(),
    }
    return build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id=canonical,
        eli=canonical.split("~")[0],
        eli_url=bundle["diploma"]["ConsolidadaConteudoDetalhe"]["DiplomaFrag"]["ELI"],
        eli_type=eli_type,
        region=region,
        sitemap_lastmod=date(2026, 12, 17),
    )


def _corpus():
    citing = _act(
        [
            _fragment("1", "0", "Diploma", "A Região Autónoma decreta:", index=0),
            _fragment("2", "1", "Livro I", "", index=1),
            _fragment("3", "2", "Título I", "", index=2),
            _fragment("4", "3", "Capítulo I", "", index=3),
            _fragment(
                "5",
                "4",
                "Artigo 1.º",
                "\n".join(
                    [
                        "Remissões internas e externas:",
                        "nos termos do n.º 2 do artigo 5.º;",
                        "o regime da alínea b) do número anterior;",
                        "o presente diploma;",
                        "o Decreto-Lei n.º 123/2001, de 5 de maio;",
                        "a Lei n.º 7/2009;",
                        "o Código do Trabalho;",
                        "o DLR n.º 14/2024/A;",
                        "os artigos 3.º a 7.º;",
                        "a Directiva n.º 91/533/CEE;",
                        "publicado no Diário da República e na EN222.",
                    ]
                ),
                index=4,
            ),
            _fragment(
                "6",
                "4",
                "Artigo 2.º",
                "São deveres, como dispõe o artigo anterior:\n"
                "a) cumprir o horário\n"
                "b) guardar sigilo\n"
                "i) mesmo após a cessação\n"
                "ii) incluindo estagiários\n"
                "c) usar o cartão",
                index=5,
            ),
            _fragment("7", "4", "Artigo 3.º", "Texto.", index=6),
            _fragment("8", "4", "Artigo 4.º", "Texto.", index=7),
            _fragment("9", "4", "Artigo 5.º", "1 - Primeiro.\n2 - Segundo, revogado na forma.", estado="4", index=8),
            _fragment(
                "10",
                "4",
                "Artigo 6.º",
                "As referências ao artigo 3.º consideram-se feitas ao artigo 4.º.",
                index=9,
            ),
            _fragment("11", "4", "Artigo 7.º", "Texto.", index=10),
        ],
        canonical="eli/lei/1/2024/p",
        eli_type="lei",
        number="1/2024",
        year=2024,
        region="p",
        tipo="lei",
        designacao="Lei de exemplo",
        frag_id="10",
    )
    decree = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "Texto do decreto-lei.", index=1),
        ],
        canonical="eli/dec-lei/123/2001/p",
        eli_type="dec-lei",
        number="123/2001",
        year=2001,
        region="p",
        tipo="decreto-lei",
        designacao="Decreto-Lei n.º 123/2001",
        frag_id="123",
    )
    code = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "É aprovado o Código do Trabalho, em anexo.", index=1),
            _fragment("3", "1", "Anexo", "", index=2),
            _fragment("4", "3", "Artigo 1.º", "Âmbito.", index=3),
        ],
        canonical="eli/lei/7/2009/p",
        eli_type="lei",
        number="7/2009",
        year=2009,
        region="p",
        tipo="lei",
        designacao="Código do Trabalho",
        frag_id="7",
    )
    regional = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "Objecto.", index=1),
        ],
        canonical="eli/declegreg/14/2024/a",
        eli_type="declegreg",
        number="14/2024/A",
        year=2024,
        region="a",
        tipo="decreto-legislativo-regional",
        designacao="DLR de exemplo",
        frag_id="14",
    )
    primary = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "Primeiro texto.", index=1),
        ],
        canonical="eli/decregul/31/1983/p",
        eli_type="decregul",
        number="31/83",
        year=1983,
        region="p",
        tipo="decreto-regulamentar",
        designacao="Regulamento 31/83",
        frag_id="312835",
    )
    other = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "Segundo texto.", index=1),
        ],
        canonical="eli/decregul/31/1983/p~dr297783",
        eli_type="decregul",
        number="31/83",
        year=1983,
        region="p",
        tipo="decreto-regulamentar",
        designacao="Regulamento 31/83 (outro)",
        frag_id="297783",
    )
    acts = [citing, decree, code, regional, primary, other]
    return acts, CorpusIndex.from_acts(acts)


def _by_raw(refs, snippet):
    found = [ref for ref in refs if snippet in ref.raw]
    assert found, snippet
    return found[0]


def test_article_tree_uses_stored_eids_and_splits_alineas():
    acts, _index = _corpus()
    citing = acts[0]
    tree = article_tree(citing)
    by_eid = {node["eId"]: node for node in tree["nodes"]}
    for division in citing.divisions:
        assert division.eId in by_eid
        _stored, base = division_eid_base(division.body_id, division.kind, division.label)
        assert division.eId == base or division.eId.startswith(base + "__")
        assert by_eid[division.eId]["akn"]
    # Livro I is a direct child of the diploma, so the normaliser gives it its own body.
    article = by_eid["anx__art_2"]
    assert article["kind"] == "artigo"
    assert article["akn"] == "article"
    letters = [node for node in tree["nodes"] if node["parent_eId"] == "anx__art_2" and node["kind"] == "alinea"]
    assert [node["number"] for node in letters] == ["a", "b", "c"]
    assert by_eid["anx__art_2__al_b"]["akn"] == "point"
    subs = [node for node in tree["nodes"] if node["parent_eId"] == "anx__art_2__al_b"]
    assert [node["number"] for node in subs] == ["i", "ii"]
    assert subs[0]["akn"] == "indent"
    assert "cumprir o horário" in by_eid["anx__art_2__al_a"]["text"]
    assert tree["division_eid_mismatches"] == 0
    assert "anx__art_5__num_2" in by_eid
    assert by_eid["anx__art_5__num_2"]["kind"] == "numero"
    assert by_eid["anx__art_5__num_2"]["akn"] == "paragraph"


def test_citation_forms_and_false_alarms():
    acts, index = _corpus()
    refs = extract_references(acts[0], index)
    raws = [ref.raw for ref in refs]
    assert not any("Diário da República" in raw or "EN222" in raw for raw in raws)

    nested = _by_raw(refs, "n.º 2 do artigo 5.º")
    assert nested.structure.selectors[0].article == "5"
    assert nested.structure.selectors[0].number == "2"
    assert nested.status is ReferenceStatus.repealed

    relative = _by_raw(refs, "alínea b) do número anterior")
    assert relative.structure.relative == "previous_number"
    assert relative.structure.selectors[0].alinea == "b"
    assert relative.structure.target_act == "this"

    previous = _by_raw(refs, "artigo anterior")
    assert previous.structure.relative == "previous_article"
    assert previous.structure.selectors[0].article == "1"

    diploma = _by_raw(refs, "presente diploma")
    assert diploma.structure.relative == "this_act"
    assert diploma.status is ReferenceStatus.resolved

    decree = _by_raw(refs, "Decreto-Lei n.º 123/2001, de 5 de maio")
    assert decree.structure.target_act == "eli/dec-lei/123/2001/p"
    assert decree.status is ReferenceStatus.resolved
    assert "de 5 de maio" in decree.raw

    law = _by_raw(refs, "Lei n.º 7/2009")
    assert law.structure.target_act == "eli/lei/7/2009/p"

    code = _by_raw(refs, "Código do Trabalho")
    assert code.structure.target_act == "eli/lei/7/2009/p"
    assert code.status is ReferenceStatus.resolved

    regional = _by_raw(refs, "DLR n.º 14/2024/A")
    assert regional.structure.target_act == "eli/declegreg/14/2024/a"
    assert regional.status is ReferenceStatus.resolved

    span = _by_raw(refs, "artigos 3.º a 7.º")
    assert span.structure.selectors[0].article == "3"
    assert span.structure.selectors[0].article_end == "7"

    eu = _by_raw(refs, "Directiva n.º 91/533/CEE")
    assert eu.status is ReferenceStatus.eu
    assert eu.structure.target_act == "eu:dir/91/533/CEE"

    saved = _by_raw(refs, "artigo 3.º")
    assert saved.note == "reference_redirected"
    assert saved.status is ReferenceStatus.historical


def test_abbreviation_outside_the_corpus_is_not_ingested():
    acts, index = _corpus()
    for article in acts[0].articles:
        article.text = ""
        article.numbers = []
        article.numbers_split = False
    acts[0].articles[0].text = "Aplica-se o DL n.º 50/1999, de 1 de janeiro."
    refs = extract_references(acts[0], index)
    assert len(refs) == 1
    assert refs[0].structure.target_act == "external:decreto-lei/50/1999/p"
    assert refs[0].status is ReferenceStatus.not_ingested
    assert "de 1 de janeiro" in refs[0].raw


def test_pending_repeal_uses_a_later_effective_date():
    acts, index = _corpus()
    rules = future_changes(
        [
            {
                "type": "repeals",
                "target_canonical_id": "eli/lei/1/2024/p",
                "affected_label": "Artigo 3.º",
                "effective_date": "2027-01-01",
            },
            {
                "type": "repeals",
                "target_canonical_id": "eli/lei/1/2024/p",
                "affected_label": "Artigo 4.º",
                "effective_date": "2020-01-01",
            },
        ],
        date(2026, 12, 17),
    )
    refs = extract_references(acts[0], index)
    ranged = _by_raw(refs, "artigos 3.º a 7.º")
    apply_pending_repeal(ranged, rules, citing_article="1", citing_suffix=None)
    assert ranged.status is ReferenceStatus.pending_repeal
    assert "2027-01-01" in (ranged.note or "")


def test_collision_resolves_by_diploma_id_and_is_ambiguous_by_number():
    acts, index = _corpus()
    by_dr = {"312835": ["eli/decregul/31/1983/p"], "297783": ["eli/decregul/31/1983/p~dr297783"]}
    resolved, status = resolve_relation_source("pt:decreto-regulamentar:31/83:dr297783", index, by_dr)
    assert resolved == "eli/decregul/31/1983/p~dr297783"
    assert status == "resolved"
    # No diploma id, and both consolidations share the number.
    _resolved, status = resolve_relation_source("pt:decreto-regulamentar:31/83:dr0", index, {})
    assert status == "ambiguous"
    missing, status = resolve_relation_source("pt:lei:99/1999:dr1", index, {})
    assert missing is None
    assert status == "not_ingested"


def test_code_title_accepts_de_or_do():
    """The consolidated title is 'Código de Processo Civil'. Citations often write 'do'."""
    code = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "É aprovado o Código de Processo Civil.", index=1),
            _fragment("3", "1", "Anexo", "", index=2),
            _fragment("4", "3", "Artigo 1.º", "Âmbito.", index=3),
        ],
        canonical="eli/lei/41/2013/p",
        eli_type="lei",
        number="41/2013",
        year=2013,
        region="p",
        tipo="lei",
        designacao="Código de Processo Civil - CPC",
        frag_id="41",
    )
    citing = _act(
        [
            _fragment("1", "0", "Diploma", "", index=0),
            _fragment("2", "1", "Artigo 1.º", "Aplica-se o Código do Processo Civil.", index=1),
        ],
        canonical="eli/lei/15/2002/p",
        eli_type="lei",
        number="15/2002",
        year=2002,
        region="p",
        tipo="lei",
        designacao="Lei de processo",
        frag_id="15",
    )
    index = CorpusIndex.from_acts([code, citing])
    refs = extract_references(citing, index)
    assert len(refs) == 1
    assert refs[0].structure.target_act == "eli/lei/41/2013/p"
    assert refs[0].status is ReferenceStatus.resolved


def test_ci_subset_is_deterministic():
    first = in_ci_subset("eli/lei/7/2009/p")
    assert in_ci_subset("eli/lei/7/2009/p") is first
    assert in_ci_subset("eli/lei/7/2009/p") in {True, False}
