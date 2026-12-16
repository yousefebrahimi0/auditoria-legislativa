# Contributing

Phase 2 is in progress. The collector covers the three prototype acts, the citation sample, the contract-test gate, and `legiaudit collect-full`. Do not run `collect-full` without `--limit` from this tree or in CI. The full corpus is collected on the owner's machine. Do not start the detectors from this tree.

- Python 3.12, managed by uv. `uv sync --locked` then `uv run pytest` and `uv run legiaudit validate`.
- Raw DRE bytes go to object storage (local directory, or R2 when the four `R2_*` environment variables are set). Do not commit them and do not add Git LFS.
- PGDL and Tribunal Constitucional pages are compare-only. `tests/test_compare_only.py` fails if their hosts show up under `data/`.
- Lean lives in `lean/` and has its own workflow. Do not make the Python workflow depend on it.
- A Lean result counts only when `lean/corpus.lock.json` matches `data/manifests/prototype-3acts.jsonl`. Regenerate with `uv run legiaudit collect-prototype` (or `legiaudit` after a frozen manifest is already on disk) rather than editing the shard by hand.
- Dataset and findings: CC BY 4.0, with credit to Yousef Ebrahimi and a link to this repository. Code: Apache-2.0.
