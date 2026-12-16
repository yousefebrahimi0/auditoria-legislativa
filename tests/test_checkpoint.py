import json
from datetime import UTC, datetime

from legiaudit.collect.checkpoint import FetchCheckpoint
from legiaudit.storage.client import LocalStorage, put_raw

PAGE = "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475"


def _store(storage: LocalStorage, role: str, payload: dict) -> dict:
    body = json.dumps({"data": payload}).encode("utf-8")
    digest, key = put_raw(
        storage,
        source="dre",
        url=f"https://diariodarepublica.pt/dr/screenservices/{role}",
        body=body,
        ext="json",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        method="POST",
        content_type="application/json",
        version_token="token-a",
        sitemap_lastmod=None,
        parser_version="0.2.0",
    )
    return {"storage_key": key, "http_status": 200, "sha256": digest}


def test_checkpoint_reuses_a_finished_act_and_refetches_on_redeploy(tmp_path):
    storage = LocalStorage(tmp_path / "storage")
    roles = {
        role: _store(storage, role, {role: True})
        for role in ("diploma", "tree", "timeline")
    }
    endpoints = {role: f"https://diariodarepublica.pt/dr/screenservices/{role}" for role in roles}
    checkpoint = FetchCheckpoint(tmp_path / "checkpoints" / "prototype-3acts.json")
    checkpoint.remember_act(
        PAGE,
        version_token="token-a",
        fetched_at="2026-12-16T00:00:00+00:00",
        endpoints=endpoints,
        roles=roles,
    )
    reloaded = FetchCheckpoint(checkpoint.path)
    bundle = reloaded.load_act(
        PAGE,
        version_token="token-a",
        storage=storage,
        tipo="lei",
        key="2009-34546475",
        year=2009,
        frag_id="34546475",
    )
    assert bundle is not None
    assert bundle["tree"] == {"tree": True}
    assert bundle["raw"]["diploma"][1] == 200
    assert (
        reloaded.load_act(
            PAGE,
            version_token="token-b",
            storage=storage,
            tipo="lei",
            key="2009-34546475",
            year=2009,
            frag_id="34546475",
        )
        is None
    )
    storage_key = roles["timeline"]["storage_key"]
    (tmp_path / "storage" / storage_key).unlink()
    assert (
        reloaded.load_act(
            PAGE,
            version_token="token-a",
            storage=storage,
            tipo="lei",
            key="2009-34546475",
            year=2009,
            frag_id="34546475",
        )
        is None
    )
