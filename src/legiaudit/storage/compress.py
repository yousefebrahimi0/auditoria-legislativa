"""Deterministic JSON and zstd helpers.

Canonical JSON uses sorted keys, UTF-8 and compact separators. zstd is pinned
to one compression level and one thread so the same bytes compress the same way.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import zstandard as zstd

ZSTD_LEVEL = 19


def dumps_canonical(payload: Any) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compress_bytes(data: bytes) -> bytes:
    compressor = zstd.ZstdCompressor(level=ZSTD_LEVEL, threads=1, write_checksum=False, write_content_size=True)
    return compressor.compress(data)


def decompress_bytes(data: bytes) -> bytes:
    return zstd.ZstdDecompressor().decompress(data)


def compress_json(payload: Any) -> tuple[bytes, bytes, str]:
    """Return compressed bytes, canonical JSON and the sha256 of the canonical JSON."""
    raw = dumps_canonical(payload)
    return compress_bytes(raw), raw, sha256_bytes(raw)


def decompress_json(data: bytes) -> Any:
    return json.loads(decompress_bytes(data))
