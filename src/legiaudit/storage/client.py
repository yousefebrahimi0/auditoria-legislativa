"""Storage client. Local files by default; Cloudflare R2 only when credentials exist."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import yaml

from legiaudit.paths import config_dir, repo_root
from legiaudit.sources.guard import assert_may_store
from legiaudit.storage.compress import sha256_bytes

R2_ENV = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")


class Storage(Protocol):
    backend: str

    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None: ...

    def get_bytes(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...


class LocalStorage:
    backend = "local"

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        if key.startswith("/") or ".." in Path(key).parts:
            raise ValueError(f"Refusing storage key {key!r}")
        return self.root / key

    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        # content_type is recorded in the sidecar meta, not in the object bytes.
        del content_type

    def get_bytes(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()


class R2Storage:
    backend = "r2"

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self.bucket = bucket

    def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def get_bytes(self, key: str) -> bytes:
        response = self._client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self.bucket, Key=key)
        except Exception as exc:  # boto3 ClientError
            code = getattr(getattr(exc, "response", {}), "get", lambda *_a, **_k: {})("Error", {})
            if isinstance(code, dict) and code.get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            status = getattr(getattr(exc, "response", {}), "get", lambda *_a, **_k: {})(
                "ResponseMetadata", {}
            )
            if isinstance(status, dict) and status.get("HTTPStatusCode") == 404:
                return False
            raise
        return True


def load_storage_config() -> dict[str, Any]:
    path = config_dir() / "storage.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def r2_env_status() -> dict[str, bool]:
    return {name: bool(os.environ.get(name)) for name in R2_ENV}


def open_storage(root: Path | None = None) -> Storage:
    """Use R2 when every credential env var is set. Otherwise use the local tree.

    A partial set is an error: silently falling back would hide a broken deploy.
    """
    present = r2_env_status()
    if any(present.values()) and not all(present.values()):
        missing = [name for name, ok in present.items() if not ok]
        raise RuntimeError(
            "R2 storage is only enabled when all of "
            + ", ".join(R2_ENV)
            + " are set. Missing: "
            + ", ".join(missing)
        )
    if all(present.values()):
        import boto3

        account = os.environ["R2_ACCOUNT_ID"]
        endpoint = f"https://{account}.r2.cloudflarestorage.com"
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
            region_name="auto",
        )
        bucket = os.environ["R2_BUCKET"]
        return R2Storage(client, bucket)
    cfg = load_storage_config()
    if root is None:
        env_root = os.environ.get(cfg["local"]["root_env"])
        root = Path(env_root) if env_root else repo_root() / cfg["local"]["default_root"]
    return LocalStorage(root)


def raw_key(source: str, when: datetime, digest: str, ext: str) -> str:
    cfg = load_storage_config()
    template = cfg["key_layout"]["raw"]
    return template.format(source=source, yyyy=f"{when.year:04d}", sha256=digest, ext=ext)


def meta_key_for(object_key: str) -> str:
    return object_key + ".meta.json"


def put_raw(
    storage: Storage,
    *,
    source: str,
    url: str,
    body: bytes,
    ext: str,
    fetched_at: datetime,
    http_status: int,
    method: str,
    content_type: str,
    version_token: str | None,
    sitemap_lastmod: str | None,
    parser_version: str,
    final_url: str | None = None,
) -> tuple[str, str]:
    """Store exact bytes and a sidecar. Returns (sha256, object key)."""
    assert_may_store(source, url)
    if final_url:
        assert_may_store(source, final_url)
    digest = sha256_bytes(body)
    key = raw_key(source, fetched_at, digest, ext)
    meta = {
        "source": source,
        "url": url,
        "final_url": final_url or url,
        "http_status": http_status,
        "fetched_at": fetched_at.isoformat(),
        "method": method,
        "content_type": content_type,
        "parser_version": parser_version,
        "version_token": version_token,
        "sitemap_lastmod": sitemap_lastmod,
        "sha256": digest,
        "storage_key": key,
    }
    storage.put_bytes(key, body, content_type=content_type)
    storage.put_bytes(
        meta_key_for(key),
        json.dumps(meta, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        content_type="application/json",
    )
    return digest, key
