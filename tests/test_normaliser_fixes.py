"""Regression tests for the full-crawl contract failures. Synthetic DRE shapes only."""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest

from legiaudit.collect.checkpoint import FetchCheckpoint
from legiaudit.collect.renormalize import renormalize
from legiaudit.contracts.check import check_act, duplicate_canonical_id_failures, evaluate_stored_acts
from legiaudit.model.types import Provenance, ProvisionState
from legiaudit.normalize.collisions import assign_canonical_ids, commit_canonical_claim, guard_normalized_write
from legiaudit.normalize.dre_tree import build_act
from legiaudit.normalize.identity import file_stem
from legiaudit.relations.timeline import relations_from_timeline
from legiaudit.sources.dre.client import (
    CONNECT_TIMEOUT_SECONDS,
    OVERALL_DEADLINE_SECONDS,
    POOL_TIMEOUT_SECONDS,
    READ_TIMEOUT_SECONDS,
    WRITE_TIMEOUT_SECONDS,
    DreClient,
    DreError,
)
from legiaudit.storage.client import LocalStorage, put_raw
from legiaudit.storage.compress import compress_json, decompress_json


def _fragment(fragment_id, parent, name, text, estado="6", index=0, anexo=False, epigrafe=""):
    return {
        "ConsolidacaoFragmento": {
            "Id": fragment_id,
            "PaiId": parent,
            "Name": name,
            "IndexOrdem": index,
            "IsAnexo": anexo,
            "Epigrafe": epigrafe,
        },
        "FragmentoVersao": {
            "Texto": text,
            "Epigrafe": epigrafe,
            "VersaoEstadoId": estado,
            "DataEntradaVigor": "1900-01-01T00:00:00",
            "Tituo": name,
        },
        "AlteracoesList": {"List": []},
        "Nota": {"List": []},
    }


def _bundle(items, *, eli="https://data.dre.pt/eli/lei/1/2020/p/cons/20240101/pt/html"):
    return {
        "diploma": {
            "ConsolidadaConteudoDetalhe": {
                "DiplomaFrag": {
                    "ConteudoTitle": "Lei n.º 1/2020",
                    "Designacao": "Exemplo",
                    "ELI": eli,
                    "DiplomaConsolidacaoEstadoId": "1",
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


def _act(items, **kwargs):
    bundle = _bundle(items, **kwargs)
    return build_act(
        bundle=bundle,
        artifacts=[],
        canonical_id="eli/lei/1/2020/p",
        eli="eli/lei/1/2020/p",
        eli_url=bundle["diploma"]["ConsolidadaConteudoDetalhe"]["DiplomaFrag"]["ELI"],
        eli_type="lei",
        region="p",
        sitemap_lastmod=date(2026, 12, 1),
    )


def _provenance():
    return Provenance(
        url="https://diariodarepublica.pt/dr/screenservices/example",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        version_token="tok",
        sitemap_lastmod=date(2026, 12, 1),
        parser_version="0.4.0",
        raw_sha256="abc",
        storage_key="raw/dre/2026/abc.json",
    )


def test_repeated_timeline_rows_collapse_to_one_relation():
    change = {
        "TipoModificacao": "Revoga",
        "IdentificacaoFragmento": "Artigo 2.º",
        "PathDestinoModificacao": "Anexo",
        "DataEntradaVigor": "1982-01-01",
        "FragmentoVersaoDestinoId": "9",
    }
    repeated = {
        **change,
        "Epigrafe": "(Revogado.)",
        "ConsolidacaoFragmentoIndexOrdem": "4",
    }
    act = {
        "IsDiplomaOriginal": False,
        "TipoDiploma": "Decreto-Lei",
        "Numero": "110-A/81",
        "Title": "Decreto-Lei n.º 110-A/81",
        "DiplomaLegisId": "8e",
        "LinkSitemap": "/dr/detalhe/decreto-lei/110-a-1981-8",
        "DataPublicacao": "1981-05-01",
        "ModificacaoList": {"List": [change, repeated]},
    }
    other = {
        **act,
        "Numero": "220/2008",
        "Title": "Decreto-Lei n.º 220/2008",
        "DiplomaLegisId": "220",
        "ModificacaoList": {"List": [{**change, "TipoModificacao": "Altera"}]},
    }
    timeline = {"ModificacoesList": {"List": [act, dict(act), other]}}
    rows = relations_from_timeline(
        timeline,
        target_canonical_id="eli/dec-lei/110-a/1981/p",
        provenance=_provenance(),
        version_token="tok",
        sitemap_lastmod=date(2026, 12, 1),
    )
    assert len(rows) == 2
    assert len({row.id for row in rows}) == 2
    assert sorted(row.dre_note for row in rows) == ["Altera", "Revoga"]
    again = relations_from_timeline(
        {"ModificacoesList": {"List": [other, dict(act), act]}},
        target_canonical_id="eli/dec-lei/110-a/1981/p",
        provenance=_provenance(),
        version_token="tok",
        sitemap_lastmod=date(2026, 12, 1),
    )
    assert [(row.id, row.dre_note) for row in rows] == [(row.id, row.dre_note) for row in again]


def test_empty_division_name_uses_one_fallback_for_slug_and_label():
    # The empty root stays on the decree body. A direct child of a "Diploma"
    # heading would be treated as its own annex, which is a different rule.
    items = [
        _fragment("1", "0", "", "Cabeçalho.", index=0),
        _fragment("2", "1", "Artigo 1.º", "Texto.", index=1),
        _fragment("3", "1", "", "Nota solta.", index=2),
        _fragment("4", "1", "Anexo", "", index=3, anexo=True),
        _fragment("5", "4", "", "No anexo.", index=4),
        _fragment("6", "4", "", "Ainda no anexo.", index=5),
    ]
    act = _act(items)
    eids = [division.eId for division in act.divisions]
    labels = {division.eId: division.label for division in act.divisions}
    assert eids.count("dec__outro_outro") + eids.count("dec__outro_outro__2") == 2
    assert "dec__outro_outro" in eids
    assert "dec__outro_outro__2" in eids
    assert "anx__outro_outro" in eids
    assert "anx__outro_outro__2" in eids
    assert "dec__outro_node" not in eids
    assert "anx__outro_node" not in eids
    assert labels["dec__outro_outro"] == "outro"
    assert labels["anx__outro_outro"] == "outro"
    result = check_act(act, [])
    eid_failures = [item for item in result.failures if item.error_class in {"unstable_eid", "duplicate_eid"}]
    assert eid_failures == []


def test_clean_text_keeps_comparison_cells():
    html = (
        "<table><tr>"
        "<td>&lt; 2 MW</td>"
        "<td>RC &lt; 50 % do IAS</td>"
        "</tr><tr>"
        "<td>NH3/NH4+</td>"
        "<td>&lt; 65</td>"
        "</tr></table>"
    )
    items = [
        _fragment("1", "0", "Diploma", "", index=0),
        _fragment("2", "1", "Artigo 1.º", html, index=1),
    ]
    act = _act(items)
    text = act.articles[0].text
    for cell in ("< 2 MW", "RC < 50 % do IAS", "NH3/NH4+", "< 65"):
        assert cell in text
    unit = next(item for item in act.content_units if item.role == "html_table")
    assert "< 2 MW" in unit.table_cells
    assert "NH3/NH4+" in unit.table_cells
    result = check_act(act, [])
    dropped = [item for item in result.failures if item.error_class == "dropped_annex_or_table"]
    assert dropped == []


def test_revogado_epigraph_on_an_in_force_empty_article_is_repealed():
    variants = ["(Revogado.)", "(Revogado)", "Revogado.", "  REVOGADO  "]
    items = [_fragment("1", "0", "Diploma", "Decreta:", index=0)]
    for offset, epigrafe in enumerate(variants, start=1):
        items.append(
            _fragment(
                str(offset + 1),
                "1",
                f"Artigo {offset}.º",
                "",
                estado="6",
                index=offset,
                epigrafe=epigrafe,
            )
        )
    items.append(_fragment("9", "1", "Artigo 5.º", "Mantém-se.", estado="6", index=9, epigrafe="(Revogado.)"))
    items.append(_fragment("10", "1", "Artigo 6.º", "", estado="6", index=10, epigrafe="Objeto"))
    act = _act(items)
    repealed = [article for article in act.articles if article.number in {"1", "2", "3", "4"}]
    assert len(repealed) == 4
    for article in repealed:
        assert article.state is ProvisionState.repealed
        assert article.versao_estado_id == "6"
        assert article.text == ""
        assert any("inferred as repealed" in note for note in article.dre_notes)
    kept = next(article for article in act.articles if article.number == "5")
    assert kept.state is ProvisionState.in_force
    assert kept.text == "Mantém-se."
    unexplained = next(article for article in act.articles if article.number == "6")
    assert unexplained.state is ProvisionState.in_force
    result = check_act(act, [])
    empty = [item for item in result.failures if item.error_class == "empty_article_text"]
    assert len(empty) == 1
    assert empty[0].example.endswith("art_6")


def test_request_deadline_when_the_transport_never_responds():
    class NeverResponds(httpx.BaseTransport):
        def __init__(self) -> None:
            self.release = threading.Event()
            self.calls = 0

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            self.calls += 1
            self.release.wait(30)
            return httpx.Response(200, content=b"{}")

    transport = NeverResponds()
    client = DreClient(
        interval=0,
        transport=transport,
        overall_deadline=0.2,
        max_attempts=2,
        retry_min=0,
        retry_max=0,
    )
    started = time.monotonic()
    try:
        with pytest.raises(DreError, match="overall deadline"):
            client._request("GET", "https://diariodarepublica.pt/dr/ping")
        elapsed = time.monotonic() - started
        assert transport.calls == 2
        assert elapsed < 3
    finally:
        transport.release.set()
        client.close()


def test_http_timeouts_cover_each_phase_and_retries_stop():
    client = DreClient(interval=0, max_attempts=1)
    timeout = client._http.timeout
    assert timeout.connect == CONNECT_TIMEOUT_SECONDS
    assert timeout.read == READ_TIMEOUT_SECONDS
    assert timeout.write == WRITE_TIMEOUT_SECONDS
    assert timeout.pool == POOL_TIMEOUT_SECONDS
    assert client._overall_deadline == OVERALL_DEADLINE_SECONDS
    client.close()

    class Fails(httpx.BaseTransport):
        def __init__(self) -> None:
            self.calls = 0

        def handle_request(self, request: httpx.Request) -> httpx.Response:
            self.calls += 1
            raise httpx.ConnectError("down")

    transport = Fails()
    retrying = DreClient(interval=0, transport=transport, max_attempts=3, retry_min=0, retry_max=0)
    with pytest.raises(DreError, match="3 attempts"):
        retrying._request("GET", "https://diariodarepublica.pt/dr/ping")
    assert transport.calls == 3
    retrying.close()


def test_canonical_assignment_is_independent_of_arrival_order(tmp_path: Path):
    older = _claim("312835", "1983-202345754", "1983-08-01", "1983-07-01")
    latest = _claim("297783", "1983-202402835", "2010-06-01", "1983-04-12")
    expected = {
        older["source_url"]: "eli/decregul/31/1983/p~dr312835",
        latest["source_url"]: "eli/decregul/31/1983/p",
    }
    assert assign_canonical_ids([older, latest]) == expected
    assert assign_canonical_ids([latest, older]) == expected

    for index, order in enumerate(([older, latest], [latest, older])):
        root = tmp_path / str(index)
        normalized = root / "normalized"
        seen: dict[str, str] = {}
        for claim in order:
            canonical_id = commit_canonical_claim(root, normalized, claim)
            _write_act(normalized, canonical_id, claim, text=claim["diploma_legis_id"])
            seen[claim["source_url"]] = canonical_id
        rows = []
        for path in (normalized / "acts").glob("*.json.zst"):
            payload = decompress_json(path.read_bytes())
            rows.append(payload)
        by_source = {row["source_url"]: row["canonical_id"] for row in rows}
        assert by_source == expected
        texts = {row["canonical_id"]: row["title"] for row in rows}
        assert texts["eli/decregul/31/1983/p"] == "297783"
        assert texts["eli/decregul/31/1983/p~dr312835"] == "312835"
        report = json.loads((root / "reports" / "canonical-collisions.json").read_text(encoding="utf-8"))
        assert report["collisions"][0]["primary"]["diploma_legis_id"] == "297783"
        assert report["collisions"][0]["others"][0]["canonical_id"] == "eli/decregul/31/1983/p~dr312835"
        assert duplicate_canonical_id_failures(
            [
                {"canonical_id": row["canonical_id"], "source_url": row["source_url"], "path": row["canonical_id"]}
                for row in rows
            ]
        ) == []
        del seen


def test_guard_refuses_to_overwrite_a_different_source(tmp_path: Path):
    path = tmp_path / "act.json.zst"
    _write_minimal(path, "eli/decregul/31/1983/p", "https://example.test/a", "1")
    guard_normalized_write(path, "https://example.test/a")
    with pytest.raises(RuntimeError, match="Refusing to overwrite"):
        guard_normalized_write(path, "https://example.test/b")


def test_renormalize_rebuilds_without_network_and_keeps_both_colliding_acts(tmp_path: Path, monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("renormalize contacted the network")

    monkeypatch.setattr(httpx.Client, "send", boom)
    root = tmp_path / "crawl"
    storage = LocalStorage(root / "raw")
    older_url = "https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202345754"
    later_url = "https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202402835"
    _store_act(storage, root, older_url, "202345754", "312835", "1983-08-01", "Texto 312835.")
    _store_act(storage, root, later_url, "202402835", "297783", "2010-06-01", "Texto 297783.")
    first = renormalize(root, storage=storage)
    assert first["failed"] == []
    assert first["acts"] == 2
    assert first["collisions"] == 1
    assert first["duplicate_canonical_ids"] == 0
    second = renormalize(root, storage=storage)
    assert second["acts"] == 2
    assert second["duplicate_canonical_ids"] == 0
    acts = {
        decompress_json(path.read_bytes())["canonical_id"]: decompress_json(path.read_bytes())
        for path in (root / "normalized" / "acts").glob("*.json.zst")
    }
    assert set(acts) == {"eli/decregul/31/1983/p", "eli/decregul/31/1983/p~dr312835"}
    assert "Texto 297783." in acts["eli/decregul/31/1983/p"]["articles"][0]["text"]
    assert "Texto 312835." in acts["eli/decregul/31/1983/p~dr312835"]["articles"][0]["text"]
    outcome = evaluate_stored_acts(root / "normalized")
    assert outcome["passes"] is True
    assert outcome["duplicate_canonical_ids"] == 0
    from legiaudit.cli import main

    assert main(["check-contracts", "--data-dir", str(root)]) == 0
    assert main(["renormalize", "--data-dir", str(root)]) == 0


def _claim(legis_id: str, frag: str, consolidation: str, publication: str) -> dict:
    return {
        "base_id": "eli/decregul/31/1983/p",
        "source_url": f"https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-{frag}",
        "diploma_legis_id": legis_id,
        "frag_id": frag,
        "consolidation_date": consolidation,
        "publication_date": publication,
    }


def _write_act(normalized: Path, canonical_id: str, claim: dict, text: str) -> None:
    payload = {
        "canonical_id": canonical_id,
        "source_url": claim["source_url"],
        "dr_diploma_legis_id": claim["diploma_legis_id"],
        "dr_diploma_frag_id": claim["frag_id"],
        "consolidation_date": claim["consolidation_date"],
        "publication_date": claim["publication_date"],
        "title": text,
    }
    path = normalized / "acts" / f"{file_stem(canonical_id)}.json.zst"
    path.parent.mkdir(parents=True, exist_ok=True)
    compressed, _raw, _digest = compress_json(payload)
    path.write_bytes(compressed)
    rel = normalized / "relations" / f"{file_stem(canonical_id)}.jsonl.zst"
    rel.parent.mkdir(parents=True, exist_ok=True)
    from legiaudit.storage.compress import compress_bytes, dumps_canonical

    row = {
        "target_canonical_id": canonical_id,
        "source_canonical_id": "pt:lei:1:dr1",
        "type": "repeals",
        "dre_note": "Revoga",
        "affected_label": "Artigo 1.º",
        "affected_path": None,
        "effective_date": "1984-01-01",
        "target_fragment_version_id": None,
        "id": "0000000000000000",
    }
    blob = dumps_canonical(row) + b"\n"
    rel.write_bytes(compress_bytes(blob))


def _write_minimal(path: Path, canonical_id: str, source_url: str, legis_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    compressed, _raw, _digest = compress_json(
        {
            "canonical_id": canonical_id,
            "source_url": source_url,
            "dr_diploma_legis_id": legis_id,
        }
    )
    path.write_bytes(compressed)


def _store_act(storage, root: Path, url: str, frag: str, legis_id: str, consolidation: str, text: str) -> None:
    diploma = {
        "ConsolidadaConteudoDetalhe": {
            "DiplomaFrag": {
                "ConteudoTitle": f"Decreto Regulamentar n.º 31/83 ({legis_id})",
                "Designacao": "Exemplo",
                "ELI": "https://data.dre.pt/eli/decregul/31/1983/p/cons/20100601/pt/html",
                "DiplomaConsolidacaoEstadoId": "1",
            },
            "DiplomaLegis": {
                "Id": legis_id,
                "Numero": "31/83",
                "Sumario": "Regulamenta",
                "Emissor": "Governo",
                "DataPublicacao": "1983-04-12T00:00:00",
            },
            "Serie": {"Nome": "I"},
        }
    }
    tree = {
        "LegConsBase": {
            "List": [
                _fragment("1", "0", "Diploma", "O Governo decreta:", index=0),
                _fragment("2", "1", "Artigo 1.º", text, index=1),
            ]
        },
        "DataUltimaConsolidada": consolidation,
    }
    timeline = {"ModificacoesList": {"List": []}}
    roles = {}
    endpoints = {}
    for role, payload in (("diploma", diploma), ("tree", tree), ("timeline", timeline)):
        body = json.dumps({"data": payload}).encode("utf-8")
        _digest, key = put_raw(
            storage,
            source="dre",
            url=f"https://diariodarepublica.pt/dr/screenservices/{role}/{frag}",
            body=body,
            ext="json",
            fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
            http_status=200,
            method="POST",
            content_type="application/json",
            version_token="token-a",
            sitemap_lastmod="2026-12-01",
            parser_version="0.3.0",
        )
        roles[role] = {"storage_key": key, "http_status": 200}
        endpoints[role] = f"https://diariodarepublica.pt/dr/screenservices/{role}/{frag}"
    checkpoint = FetchCheckpoint(root / "checkpoints" / "full-corpus.json")
    checkpoint.remember_act(
        url,
        version_token="token-a",
        fetched_at="2026-12-16T00:00:00+00:00",
        endpoints=endpoints,
        roles=roles,
    )
    discovery = root / "discovery" / "manifest.json"
    current = {"acts": [], "sitemaps": []}
    if discovery.is_file():
        current = json.loads(discovery.read_text(encoding="utf-8"))
    current["acts"].append(
        {
            "url": url,
            "act_type": "decreto-regulamentar",
            "year": 1983,
            "frag_id": frag,
            "lastmod": "2026-12-01",
            "sitemap_url": "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada.xml",
        }
    )
    discovery.parent.mkdir(parents=True, exist_ok=True)
    discovery.write_text(json.dumps(current), encoding="utf-8")
    run = root / "progress" / "run.json"
    run.parent.mkdir(parents=True, exist_ok=True)
    if not run.is_file():
        run.write_text(json.dumps({"corpus_tag": "full-corpus"}), encoding="utf-8")
