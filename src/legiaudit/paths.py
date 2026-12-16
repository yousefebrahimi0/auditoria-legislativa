"""Repository paths. Config and data live next to pyproject.toml, not in site-packages."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def repo_root() -> Path:
    env = os.environ.get("LEGIAUDIT_ROOT")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    for candidate in [Path.cwd(), *here.parents]:
        if (candidate / "pyproject.toml").is_file() and (candidate / "src" / "legiaudit").is_dir():
            return candidate
    raise FileNotFoundError("Could not find the auditoria-legislativa repository root")


def data_dir() -> Path:
    return repo_root() / "data"


def config_dir() -> Path:
    return repo_root() / "config"
