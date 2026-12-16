"""Offline tests for the contract gate: selection, the hard stop, and one fixture act."""

from datetime import UTC, date, datetime

import pytest

from legiaudit.collect.gate_select import (
    QUOTAS,
    SEED,
    _series_suffix,
    assign,
    rank_key,
    shortfalls,
    strata_for,
)
from legiaudit.contracts.check import (
    MAX_FAIL_FRACTION,
    MIN_ACTS_BEFORE_STOP,
    ActCheck,
    check_act,
    enforce_error_rate,
    should_stop,
)
from legiaudit.model.types import Provenance, Relation, RelationType
from legiaudit.normalize.dre_tree import build_act


def _feature(**overrides):
    base = {
        "url": "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2020-1",
        "tipo": "lei",
        "year": 2020,
        "number": "1/2020",
        "title": "Lei de exemplo",
        "rank": "0",
        "region": "p",
        "has_eli": True,
        "articles": 10,
        "text_chars": 4000,
        "annex_units": 0,
        "table_headings": 0,
        "html_tables": 0,
        "rectifies": 0,
        "republishes": 0,
    }
    base.update(overrides)
    return base


def _pool():
    """One qualifying act per quota slot, with distinct URLs and ranks."""
    rows = []
    specs = [
        ("no_article_tree", {"articles": 0, "text_chars": 200, "tipo": "portaria", "number": "1/2020", "year": 2020}),
        ("portaria_series", {"tipo": "portaria", "number": "9/2024/1", "articles": 8, "year": 2024}),
        ("very_short", {"articles": 1, "text_chars": 400, "tipo": "lei"}),
        ("very_long", {"articles": 120, "text_chars": 90000, "tipo": "decreto-lei"}),
        ("many_corrections", {"rectifies": 5, "republishes": 1, "tipo": "decreto-lei", "articles": 30}),
        ("table_heavy", {"html_tables": 4, "tipo": "portaria", "number": "2/2020", "articles": 12}),
        ("annex_heavy", {"annex_units": 5, "tipo": "decreto-lei", "articles": 20}),
        ("acores_drr", {"tipo": "decreto-regulamentar-regional", "region": "a", "number": "1/2010/A", "year": 2010}),
        ("madeira_drr", {"tipo": "decreto-regulamentar-regional", "region": "m", "number": "2/2010/M", "year": 2010}),
        ("acores_dlr", {"tipo": "decreto-legislativo-regional", "region": "a", "number": "3/2011/A", "year": 2011}),
        ("madeira_dlr", {"tipo": "decreto-legislativo-regional", "region": "m", "number": "4/2011/M", "year": 2011}),
        ("pre_1991", {"year": 1980, "tipo": "decreto-lei", "number": "10/80", "has_eli": False, "articles": 15}),
        ("national", {"year": 2018, "tipo": "lei", "articles": 12, "region": "p"}),
    ]
    index = 0
    for stratum, quota in QUOTAS:
        template = dict(next(item for name, item in specs if name == stratum))
        for slot in range(quota):
            index += 1
            url = f"https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2020-{index}"
            row = _feature(url=url, rank=f"{index:04d}", title=f"{stratum} {slot}", **template)
            # A series portaria must not also be claimed as having zero articles.
            if stratum != "no_article_tree":
                row["articles"] = max(int(row["articles"]), 1)
            rows.append(row)
    return rows


def test_series_suffix_accepts_a_lettered_supplement():
    assert _series_suffix("109/2024/1")
    assert _series_suffix("322-B/2024/1")
    assert _series_suffix("12-A/2026/1")
    assert not _series_suffix("7-A/2024")
    assert not _series_suffix("243-A/2012")
    feature = _feature(tipo="portaria", number="322-B/2024/1", year=2024, articles=8)
    thresholds = {
        "very_short_articles": 3,
        "very_short_chars": 8000,
        "very_long_articles": 80,
        "very_long_chars": 80000,
        "corrections": 4,
        "tables": 3,
        "annexes": 3,
    }
    assert "portaria_series" in strata_for(feature, thresholds)


def test_seed_and_rank_are_stable():
    assert SEED == "auditoria-legislativa-contract-gate-v1"
    url = "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2020-1"
    assert rank_key(url) == rank_key(url)
    assert rank_key(url) != rank_key(url + "-2")


def test_assignment_fills_each_quota_once():
    chosen = assign(_pool())
    assert shortfalls(chosen) == {}
    assert len(chosen) == sum(quota for _name, quota in QUOTAS)
    assert len({row["url"] for row in chosen}) == len(chosen)
    again = assign(_pool())
    assert [row["url"] for row in chosen] == [row["url"] for row in again]
    primaries = {}
    for row in chosen:
        primaries.setdefault(row["primary_stratum"], 0)
        primaries[row["primary_stratum"]] += 1
        assert row["primary_stratum"] in row["strata"]
    assert primaries == {name: quota for name, quota in QUOTAS}
    pre = [row for row in chosen if row["primary_stratum"] == "pre_1991"]
    assert pre
    assert all("pre_eli" in row["strata"] for row in pre)


def test_pre_1991_prefers_a_record_without_eli():
    rows = []
    for index, has_eli in enumerate((True, True, False, True)):
        rows.append(
            _feature(
                url=f"https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1980-{index}",
                year=1980,
                tipo="decreto-lei",
                number=f"{index}/80",
                has_eli=has_eli,
                articles=12,
                rank=f"{index}",
            )
        )
    chosen = [row for row in assign(rows) if row["primary_stratum"] == "pre_1991"]
    assert chosen
    assert any(not row["has_eli"] for row in chosen)


def test_error_rate_stop_waits_for_twenty_acts_then_trips_above_five_percent():
    def results(failed: int, total: int) -> list[ActCheck]:
        rows = []
        for index in range(total):
            empty: list = []
            rows.append(
                ActCheck(
                    canonical_id=str(index),
                    source_url="u",
                    failures=empty if index >= failed else [_fail()],
                )
            )
        return rows

    assert should_stop(results(19, 19)) is False
    assert should_stop(results(1, 37)) is False
    assert should_stop(results(2, 20)) is True
    with pytest.raises(Exception) as caught:
        enforce_error_rate(results(2, 20))
    assert caught.value.failed == 2
    assert MAX_FAIL_FRACTION == 0.05
    assert MIN_ACTS_BEFORE_STOP == 20


def _fail():
    from legiaudit.contracts.check import Failure

    return Failure("schema", "broken", "x")


def _fragment(fragment_id, parent, name, text, estado="6", index=0, anexo=False):
    return {
        "ConsolidacaoFragmento": {
            "Id": fragment_id,
            "PaiId": parent,
            "Name": name,
            "IndexOrdem": index,
            "IsAnexo": anexo,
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


def test_fixture_act_passes_the_contracts_and_explains_a_gap():
    table = "<table><tr><td>Tarifa base</td><td>12,50</td></tr></table>"
    items = [
        _fragment("1", "0", "Diploma", "A Assembleia da República decreta:", index=0),
        _fragment("2", "1", "Artigo 1.º", "É aprovado o regulamento, em anexo.", index=1),
        _fragment("3", "1", "Artigo 3.º", "Remete para o artigo 1.º.", index=2),
        _fragment("4", "1", "Artigo 4.º", "", estado="4", index=3),
        _fragment("5", "1", "Anexo I", "Quadro de taxas.", index=4),
        _fragment("6", "5", "Artigo 1.º", table, index=5),
        _fragment("7", "5", "Tabela de preços", "Ver células.", index=6),
    ]
    bundle = {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {"ConteudoTitle": "Lei n.º 1/2020", "ELI": None},
                "DiplomaLegis": {
                    "Id": "9",
                    "Numero": "1/2020",
                    "DataPublicacao": "2020-01-02",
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
    provenance = Provenance(
        url="https://diariodarepublica.pt/dr/screenservices/example",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        version_token="tok",
        sitemap_lastmod=date(2026, 12, 1),
        parser_version="0.3.0",
        raw_sha256="abc",
        storage_key="raw/dre/2026/abc.json",
    )
    act = build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id="eli/lei/1/2020/p",
        eli="eli/lei/1/2020/p",
        eli_url=None,
        eli_type="lei",
        region="p",
        sitemap_lastmod=date(2026, 12, 1),
    )
    act.version_token = "tok"
    relations = [
        Relation(
            id="0123456789abcdef",
            type=RelationType.amends,
            dre_note="Altera",
            source_canonical_id="pt:lei:2/2024:dr9",
            source_label="Lei n.º 2/2024",
            target_canonical_id=act.canonical_id,
            version_token="tok",
            sitemap_lastmod=date(2026, 12, 1),
            provenance=provenance,
        )
    ]
    # The fixture builder above does not run the citation parser. Empty references pass.
    result = check_act(act, relations)
    assert result.failures == [], [(item.error_class, item.message, item.example) for item in result.failures]
    assert any("omits" in note for note in result.explanations)
    assert all(state == "pass" for state in result.contracts.values())
    assert act.sitemap_lastmod == date(2026, 12, 1)
