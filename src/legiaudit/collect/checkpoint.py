"""Resume an interrupted DRE collect without repeating finished requests.

The file lives under `.local/checkpoints/` and is never committed. A hit is
valid only for the same DRE versionToken and only when every stored object
is still in the storage backend. A redeploy, or a missing object, refetches.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from legiaudit import PARSER_VERSION
from legiaudit.paths import repo_root
from legiaudit.storage.client import Storage

ROLES = ("diploma", "tree", "timeline")


def checkpoint_path(corpus_tag: str, directory: Path | None = None) -> Path:
    """Checkpoint file for one corpus tag.

    The prototype and the samples keep using ``.local/checkpoints``. The full
    crawl passes ``<data-dir>/checkpoints`` so a run can live entirely outside
    the committed tree.
    """
    base = directory if directory is not None else repo_root() / ".local" / "checkpoints"
    return base / f"{corpus_tag}.json"


class FetchCheckpoint:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, Any] = {}
        if path.is_file():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.entries = loaded

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.entries, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def remember_act(
        self,
        page_url: str,
        *,
        version_token: str,
        fetched_at: str,
        endpoints: dict[str, str],
        roles: dict[str, dict[str, Any]],
    ) -> None:
        self.entries[page_url] = {
            "version_token": version_token,
            "fetched_at": fetched_at,
            "endpoints": endpoints,
            "roles": roles,
        }
        self.save()

    def load_act(
        self,
        page_url: str,
        *,
        version_token: str,
        storage: Storage,
        tipo: str,
        key: str,
        year: int,
        frag_id: str,
    ) -> dict[str, Any] | None:
        entry = self.entries.get(page_url)
        if not isinstance(entry, dict) or entry.get("version_token") != version_token:
            return None
        return self._bundle(page_url, entry, storage, tipo, key, year, frag_id, version_token)

    def load_stored_act(self, page_url: str, storage: Storage) -> dict[str, Any] | None:
        """Load a stored diploma, tree and timeline without comparing the live DRE token.

        Renormalise uses this so a later DRE redeploy does not block a rebuild
        from bytes already on disk. No network.
        """
        from legiaudit.sources.dre.client import DreError, parse_consolidated_url

        try:
            tipo, key, year, frag_id = parse_consolidated_url(page_url)
        except DreError:
            return None
        entry = self.entries.get(page_url)
        if not isinstance(entry, dict):
            return None
        token = entry.get("version_token")
        if not isinstance(token, str):
            return None
        return self._bundle(page_url, entry, storage, tipo, key, year, frag_id, token)

    def _bundle(
        self,
        page_url: str,
        entry: dict[str, Any],
        storage: Storage,
        tipo: str,
        key: str,
        year: int,
        frag_id: str,
        version_token: str,
    ) -> dict[str, Any] | None:
        roles = entry.get("roles")
        endpoints = entry.get("endpoints")
        if not isinstance(roles, dict) or not isinstance(endpoints, dict):
            return None
        if any(role not in roles or role not in endpoints for role in ROLES):
            return None
        raw: dict[str, tuple[bytes, int]] = {}
        data: dict[str, dict[str, Any]] = {}
        for role in ROLES:
            info = roles[role]
            storage_key = info.get("storage_key") if isinstance(info, dict) else None
            if not isinstance(storage_key, str) or not storage.exists(storage_key):
                return None
            body = storage.get_bytes(storage_key)
            parsed = json.loads(body)
            payload = parsed.get("data") if isinstance(parsed, dict) else None
            if not isinstance(payload, dict):
                return None
            status = info.get("http_status", 200)
            raw[role] = (body, int(status))
            data[role] = payload
        fetched_at = entry.get("fetched_at")
        if not isinstance(fetched_at, str):
            return None
        return {
            "page_url": page_url,
            "tipo": tipo,
            "key": key,
            "year": year,
            "frag_id": frag_id,
            "version_token": version_token,
            "fetched_at": fetched_at,
            "parser_version": PARSER_VERSION,
            "diploma": data["diploma"],
            "tree": data["tree"],
            "timeline": data["timeline"],
            "raw": raw,
            "endpoints": {role: str(endpoints[role]) for role in ROLES},
        }
