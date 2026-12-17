"""Write JSON Schema files from the Pydantic models."""

from __future__ import annotations

import json
from pathlib import Path

from legiaudit.model.types import Act, AuditFinding, CorpusManifestRow, Finding, Relation
from legiaudit.paths import repo_root

SCHEMAS: dict[str, type] = {
    "act.schema.json": Act,
    "relation.schema.json": Relation,
    "finding.schema.json": Finding,
    "audit-finding.schema.json": AuditFinding,
    "manifest-row.schema.json": CorpusManifestRow,
}


def schema_dir() -> Path:
    return repo_root() / "schemas"


def export_schemas(directory: Path | None = None) -> dict[str, dict]:
    directory = directory or schema_dir()
    directory.mkdir(parents=True, exist_ok=True)
    written: dict[str, dict] = {}
    for name, model in SCHEMAS.items():
        payload = model.model_json_schema()
        text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
        (directory / name).write_text(text, encoding="utf-8")
        written[name] = payload
    return written


def load_schema(name: str) -> dict:
    return json.loads((schema_dir() / name).read_text(encoding="utf-8"))
