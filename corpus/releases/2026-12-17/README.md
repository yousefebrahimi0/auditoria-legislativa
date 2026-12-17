# Corpus release 2026-12-17

This is the first frozen corpus release of Auditoria Legislativa. It holds the current consolidated text of 6,099 acts collected from the Diário da República Eletrónico (DRE), including the Açores and Madeira regional acts, plus the relations of each act.

The data was produced with the code at commit `ab5c100`. `RELEASE.json` lists every file with its size, sha256 and file count, the corpus counts and the licence.

## Contents

| Path | What it is |
| --- | --- |
| `shards/acts-nacional-dec-lei.tar.xz` | 2,187 national decreto-lei acts |
| `shards/acts-nacional-other.tar.xz` | 3,417 other national acts |
| `shards/acts-regional.tar.xz` | 495 Açores and Madeira regional acts |
| `shards/relations.tar.xz` | 6,099 relation files, one per act |
| `reports/` | Coverage, collision and failed-act reports from the crawl. The two large ones are xz-compressed. |
| `discovery/manifest.json.xz` | The discovery manifest (6,148 sitemap URLs), xz-compressed |
| `RELEASE.json` | Release manifest |
| `SHA256SUMS` | sha256 of every other file in this directory |

Each shard is a tar archive compressed with xz. Inside, the files keep their layout under `normalized/`:

- `acts/<id>.json.zst`: one normalised act per file, compressed with zstandard.
- `relations/<id>.jsonl.zst`: the relations of that act, one JSON object per line, compressed with zstandard.

The tar archives are deterministic: members are sorted by name, with mtime 0, owner and group 0, and mode 0644.

## Verify

From this directory:

```bash
sha256sum -c SHA256SUMS
```

## Extract

Extract all four shards into one directory. This recreates `normalized/acts/` and `normalized/relations/`:

```bash
mkdir -p extracted/normalized
for s in shards/*.tar.xz; do tar -xJf "$s" -C extracted/normalized; done
```

If `tar` cannot run `xz`, decompress first with Python, which includes xz support:

```bash
mkdir -p extracted/normalized
for s in shards/*.tar.xz; do
  python3 -c 'import lzma, sys; sys.stdout.buffer.write(lzma.decompress(open(sys.argv[1], "rb").read()))' "$s" | tar -xf - -C extracted/normalized
done
```

To decompress the reports and the discovery manifest:

```bash
xz -dk reports/normalized-manifest.jsonl.xz reports/canonical-claims.json.xz discovery/manifest.json.xz
# or: python3 -c 'import lzma, sys; open(sys.argv[1][:-3], "wb").write(lzma.decompress(open(sys.argv[1], "rb").read()))' reports/normalized-manifest.jsonl.xz
```

## Check the extracted files

`reports/normalized-manifest.jsonl` has one JSON object per line with `relpath`, `role`, `canonical_id`, `bytes` and `sha256`. `bytes` and `sha256` describe the **decompressed** JSON content of each `.zst` file, not the `.zst` bytes. This script checks every extracted file against it and needs the project's dependencies (`uv sync`):

```bash
uv run python - <<'PY'
import hashlib, json, pathlib, zstandard
root = pathlib.Path("extracted/normalized")
d = zstandard.ZstdDecompressor()
rows = [json.loads(l) for l in open("reports/normalized-manifest.jsonl")]
bad = 0
for r in rows:
    data = d.decompress((root / r["relpath"]).read_bytes(), max_output_size=1 << 30)
    if len(data) != r["bytes"] or hashlib.sha256(data).hexdigest() != r["sha256"]:
        bad += 1
on_disk = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
extra = on_disk - {r["relpath"] for r in rows}
print(f"{len(rows)} manifest rows, {bad} mismatches, {len(extra)} files not in the manifest")
raise SystemExit(1 if bad or extra else 0)
PY
```

The sha256 of the decompressed `reports/normalized-manifest.jsonl` is `105c6ff1daee22bca14713fc4b0fd14cb1587ec476105fdadf886a4626ef7441`.

To re-run the contract check on the extracted copy:

```bash
uv run legiaudit check-contracts --data-dir extracted
```

## Coverage

- 6,148 URLs were discovered in the DRE sitemaps.
- 6,099 acts were collected and normalised.
- 49 URLs failed because DRE returns an empty, unpublished response for them. 37 of these are covered elsewhere: they are ids of amending, rectifying or revoking acts whose changes appear in the stored relations. The other 12 are unpublished stubs that could not be identified.
- 0 contract failures.
- 1 canonical-id collision: two DRE diplomas for Decreto Regulamentar n.º 31/83 share one ELI. Both are kept, as `eli/decregul/31/1983/p` and `eli/decregul/31/1983/p~dr297783`.

See `reports/coverage.md` and `reports/coverage-addendum.md` for details.

## Licence

The dataset is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Yousef Ebrahimi and link to the repository, for example:

> Source: Auditoria Legislativa by Yousef Ebrahimi, https://github.com/yousefebrahimi0/auditoria-legislativa (CC BY 4.0)

See `LICENSE-DATA` in the repository root.
