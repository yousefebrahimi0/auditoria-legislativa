import json

import pytest

from legiaudit.sources.guard import CompareOnlyError
from legiaudit.storage.client import open_storage, put_raw, r2_env_status
from legiaudit.storage.compress import compress_json, decompress_json, sha256_bytes


def test_canonical_json_is_deterministic():
    payload = {"b": 1, "a": "ção"}
    first, raw1, digest1 = compress_json(payload)
    second, raw2, digest2 = compress_json(payload)
    assert raw1 == raw2
    assert first == second
    assert digest1 == digest2 == sha256_bytes(raw1)
    assert decompress_json(first) == payload
    assert raw1 == b'{"a":"\xc3\xa7\xc3\xa3o","b":1}'


def test_local_roundtrip_and_compare_only(tmp_path, monkeypatch):
    for name in r2_env_status():
        monkeypatch.delenv(name, raising=False)
    storage = open_storage(tmp_path)
    assert storage.backend == "local"
    from datetime import UTC, datetime

    digest, key = put_raw(
        storage,
        source="dre",
        url="https://diariodarepublica.pt/dr/example",
        body=b'{"ok":true}',
        ext="json",
        fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
        http_status=200,
        method="POST",
        content_type="application/json",
        version_token="token",
        sitemap_lastmod="2024-06-25",
        parser_version="0.2.0",
    )
    assert storage.get_bytes(key) == b'{"ok":true}'
    meta = json.loads(storage.get_bytes(key + ".meta.json"))
    assert meta["sha256"] == digest
    assert "secret" not in json.dumps(meta).lower()
    with pytest.raises(CompareOnlyError):
        put_raw(
            storage,
            source="pgdl",
            url="https://www.pgdlisboa.pt/leis/lei_mostra_articulado.php?nid=1047",
            body=b"nope",
            ext="html",
            fetched_at=datetime(2026, 12, 16, tzinfo=UTC),
            http_status=200,
            method="GET",
            content_type="text/html",
            version_token=None,
            sitemap_lastmod=None,
            parser_version="0.2.0",
        )


def test_partial_r2_env_is_an_error(monkeypatch):
    for name in r2_env_status():
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("R2_ACCOUNT_ID", "abc")
    with pytest.raises(RuntimeError, match="R2_ACCESS_KEY_ID"):
        open_storage()


def test_r2_backend_turns_on_when_env_is_complete(monkeypatch):
    monkeypatch.setenv("R2_ACCOUNT_ID", "account")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "key")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("R2_BUCKET", "auditoria-legislativa")
    captured: dict = {}

    def client(service, **kwargs):
        captured["service"] = service
        captured["kwargs"] = kwargs
        return object()

    import boto3

    monkeypatch.setattr(boto3, "client", client)
    storage = open_storage()
    assert storage.backend == "r2"
    assert captured["service"] == "s3"
    assert captured["kwargs"]["endpoint_url"] == "https://account.r2.cloudflarestorage.com"
    assert captured["kwargs"]["aws_access_key_id"] == "key"
    assert storage.bucket == "auditoria-legislativa"
