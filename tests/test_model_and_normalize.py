from datetime import UTC, date, datetime

from legiaudit.model.schema_export import SCHEMAS
from legiaudit.model.types import Provenance, ReferenceStatus
from legiaudit.normalize.dre_tree import build_act
from legiaudit.normalize.identity import canonical_identity
from legiaudit.relations.timeline import relations_from_timeline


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


def test_reference_statuses_match_the_plan():
    assert {item.value for item in ReferenceStatus} == {
        "resolved",
        "missing",
        "repealed",
        "pending_repeal",
        "ambiguous",
        "historical",
        "eu",
        "external_named",
        "not_ingested",
        "unverifiable_structure",
    }


def test_pre_1991_id_and_eli_id():
    canonical, eli, eli_type, region = canonical_identity(
        type_slug="decreto-lei",
        number="47344/66",
        year=1966,
        frag_id="34509075",
        eli_url=None,
        is_regional=False,
    )
    assert eli is None
    assert eli_type == "dec-lei"
    assert region == "p"
    assert canonical == "pt:dec-lei:47344/66:1966:dr34509075"
    canonical, eli, _eli_type, region = canonical_identity(
        type_slug="lei",
        number="7/2009",
        year=2009,
        frag_id="34546475",
        eli_url="https://data.dre.pt/eli/lei/7/2009/p/cons/20250327/pt/html",
        is_regional=False,
    )
    assert canonical == eli == "eli/lei/7/2009/p"
    assert region == "p"


def test_numbering_bodies_and_number_split():
    items = [
        _fragment("1", "0", "Diploma", "A Assembleia da República decreta:", index=0),
        _fragment(
            "2",
            "1",
            "Artigo 1.º",
            "É aprovado o Código de Exemplo, que se publica em anexo.",
            index=1,
        ),
        _fragment("3", "1", "Artigo 2.º", "1 - Primeiro.\n2 - Segundo.", index=2),
        _fragment("4", "1", "CÓDIGO DE EXEMPLO", "", index=3),
        _fragment("5", "4", "Artigo 1.º", "Texto do código.", index=4),
        _fragment("6", "4", "Artigo 2.º", "Revogado.", estado="4", index=5),
    ]
    bundle = {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {
                    "ConteudoTitle": "Lei n.º 1/2020",
                    "Designacao": "Código de Exemplo",
                    "ELI": "https://data.dre.pt/eli/lei/1/2020/p/cons/20240101/pt/html",
                    "DiplomaConsolidacaoEstadoId": "4",
                },
                "DiplomaLegis": {
                    "Id": "9",
                    "Numero": "1/2020",
                    "Sumario": "Aprova",
                    "Emissor": "Assembleia da República",
                    "DataPublicacao": "2020-01-02T00:00:00Z",
                },
                "Serie": {"Nome": "I"},
            }
        },
        "tree": {"LegConsBase": {"List": items}, "DataUltimaConsolidada": "2024-01-01"},
        "key": "2020-1",
        "year": 2020,
        "frag_id": "1",
        "tipo": "lei",
        "page_url": "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2020-1",
        "version_token": "tok",
        "fetched_at": datetime(2026, 12, 16, tzinfo=UTC).isoformat(),
    }
    act = build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id="eli/lei/1/2020/p",
        eli="eli/lei/1/2020/p",
        eli_url=bundle["diploma"]["ConsolidadaConteudoDetalhe"]["DiplomaFrag"]["ELI"],
        eli_type="lei",
        region="p",
        sitemap_lastmod=None,
    )
    by_eid = {article.eId: article for article in act.articles}
    assert "dec__art_1" in by_eid
    assert "anx__art_1" in by_eid
    assert by_eid["dec__art_1"].eId != by_eid["anx__art_1"].eId
    assert act.approved_title.startswith("Código de Exemplo")
    assert [unit.number for unit in by_eid["dec__art_2"].numbers] == ["1", "2"]
    assert by_eid["anx__art_2"].state.value == "repealed"
    assert {body.id for body in act.numbering_bodies} >= {"dec", "anx"}
    ActSchema = SCHEMAS["act.schema.json"]
    assert ActSchema.__name__ == "Act"


def test_timeline_relations_keep_effective_dates_and_tc():
    provenance = Provenance(
        url="https://diariodarepublica.pt/dr/screenservices/example",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        version_token="tok",
        sitemap_lastmod=None,
        parser_version="0.2.0",
        raw_sha256="abc",
        storage_key="raw/dre/2026/abc.json",
    )
    timeline = {
        "ModificacoesList": {
            "List": [
                {
                    "IsDiplomaOriginal": True,
                    "TipoDiploma": "Lei",
                    "Numero": "1/2020",
                    "Title": "Lei n.º 1/2020",
                    "DiplomaLegisId": "1",
                    "LinkSitemap": "/dr/detalhe/lei/1-2020-1",
                    "DataPublicacao": "2020-01-02",
                    "ModificacaoList": {"List": []},
                },
                {
                    "IsDiplomaOriginal": False,
                    "TipoDiploma": "Lei",
                    "Numero": "2/2024",
                    "Title": "Lei n.º 2/2024",
                    "DiplomaLegisId": "2",
                    "LinkSitemap": "/dr/detalhe/lei/2-2024-2",
                    "DataPublicacao": "2024-03-01",
                    "ModificacaoList": {
                        "List": [
                            {
                                "TipoModificacao": "Revoga",
                                "IdentificacaoFragmento": "Artigo 2.º",
                                "PathDestinoModificacao": "Anexo",
                                "DataEntradaVigor": "2026-01-01",
                                "FragmentoVersaoDestinoId": "9",
                            }
                        ]
                    },
                },
                {
                    "IsDiplomaOriginal": False,
                    "TipoDiploma": "Acórdão do Tribunal Constitucional",
                    "Numero": "1/2010",
                    "Title": "Acórdão 1/2010",
                    "DiplomaLegisId": "3",
                    "LinkSitemap": "/dr/detalhe/acordao-tribunal-constitucional/1-2010-3",
                    "DataPublicacao": "2010-11-08",
                    "ModificacaoList": {
                        "List": [
                            {
                                "TipoModificacao": "Nota",
                                "IdentificacaoFragmento": "Diploma",
                                "DataEntradaVigor": "2010-01-01",
                            }
                        ]
                    },
                },
            ]
        }
    }
    rows = relations_from_timeline(
        timeline,
        target_canonical_id="eli/lei/1/2020/p",
        provenance=provenance,
        version_token="tok",
        sitemap_lastmod=None,
    )
    assert len(rows) == 2
    repeal = next(row for row in rows if row.type.value == "repeals")
    assert repeal.effective_date.isoformat() == "2026-01-01"
    assert repeal.dre_note == "Revoga"
    fog = next(row for row in rows if row.type.value == "declared_unconstitutional_fog")
    assert "tribunal" in fog.source_canonical_id


def test_unnumbered_retificacao_gets_a_source_token():
    provenance = Provenance(
        url="https://diariodarepublica.pt/dr/screenservices/example",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        version_token="tok",
        sitemap_lastmod=None,
        parser_version="0.3.0",
        raw_sha256="abc",
        storage_key="raw/dre/2026/abc.json",
    )
    timeline = {
        "ModificacoesList": {
            "List": [
                {
                    "IsDiplomaOriginal": False,
                    "TipoDiploma": "Declaração",
                    "Numero": "",
                    "Title": "Declaração - 1.ª Série",
                    "DiplomaLegisId": "435808",
                    "LinkSitemap": "/dr/detalhe/declaracao/1983-435808",
                    "DataPublicacao": "1983-05-01",
                    "ModificacaoList": {"List": [{"TipoModificacao": "Retifica"}]},
                }
            ]
        }
    }
    rows = relations_from_timeline(
        timeline,
        target_canonical_id="eli/declegreg/17/1983/a",
        provenance=provenance,
        version_token="tok",
        sitemap_lastmod=date(2026, 12, 1),
    )
    assert rows[0].source_canonical_id == "pt:declaracao:unnumbered:dr435808"
    assert rows[0].source_number is None
