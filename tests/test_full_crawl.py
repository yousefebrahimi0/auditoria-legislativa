"""Offline tests for the resumable full-corpus crawl. No network."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import pytest

from legiaudit.collect.checkpoint import checkpoint_path
from legiaudit.collect.discover import (
    acts_from_sitemaps,
    discover_sitemaps,
    discovery_sha256,
    load_sitemap_urls,
    region_for_slug,
)
from legiaudit.collect.full import (
    ActResult,
    assert_safe_output,
    collect_full,
    crawl_status,
    default_data_dir,
    request_stop,
)
from legiaudit.contracts.check import MIN_ACTS_BEFORE_STOP
from legiaudit.paths import repo_root
from legiaudit.sources.dre.client import DreError
from legiaudit.sources.dre.sitemap import next_numbered_sitemap_url
from legiaudit.storage.client import LocalStorage

INDEX_URL, CONSOLIDATED_URL = load_sitemap_urls()
SECOND_URL = next_numbered_sitemap_url(CONSOLIDATED_URL)
THIRD_URL = next_numbered_sitemap_url(SECOND_URL)
assert SECOND_URL and THIRD_URL
DIARIO_URL = "https://files.diariodarepublica.pt/sitemap/diario-republica-sitemap-1.xml"


def _act(tipo: str, year: int, frag: str) -> str:
    return f"https://diariodarepublica.pt/dr/legislacao-consolidada/{tipo}/{year}-{frag}"


def _urlset(pairs: list[tuple[str, str]]) -> bytes:
    rows = []
    for url, lastmod in pairs:
        rows.append(f"<url><loc>{url}</loc><lastmod>{lastmod}</lastmod></url>")
    body = (
        "<?xml version='1.0' encoding='UTF-8'?>"
        "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
        + "".join(rows)
        + "</urlset>"
    )
    return body.encode("utf-8")


def _index(locs: list[str]) -> bytes:
    rows = "".join(f"<sitemap><loc>{loc}</loc></sitemap>" for loc in locs)
    body = (
        "<?xml version='1.0' encoding='UTF-8'?>"
        "<sitemapindex xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
        + rows
        + "</sitemapindex>"
    )
    return body.encode("utf-8")


class FakeClient:
    def __init__(self, docs: dict[str, bytes]) -> None:
        self.docs = docs
        self.calls: list[str] = []
        self.version_token = "token-test"
        self.requests_made = 0

    def prepare(self) -> None:
        self.requests_made += 1

    def close(self) -> None:
        return None

    def fetch_bytes(self, url: str) -> tuple[int, bytes, str]:
        self.requests_made += 1
        self.calls.append(url)
        if url not in self.docs:
            raise DreError(f"GET {url} -> 404", status=404)
        return 200, self.docs[url], url


def _corpus_docs() -> tuple[dict[str, bytes], list[str]]:
    """Index lists only sitemap-1. sitemap-2 is found by the numbered-sibling probe."""
    first = [
        (_act("decreto-legislativo-regional", 2006, "200"), "2024-06-25"),
        (_act("decreto", 1975, "600"), "2024-06-25"),
        (_act("lei", 2009, "100"), "2024-06-01"),
        (_act("portaria", 2024, "500"), "2024-06-25"),
    ]
    second = [
        (_act("resolucao-assembleia-legislativa-regiao-autonoma-acores", 2020, "300"), "2024-06-25"),
        (_act("resolucao-assembleia-legislativa-regiao-autonoma-madeira", 2021, "400"), "2024-06-25"),
    ]
    docs = {
        INDEX_URL: _index([CONSOLIDATED_URL, DIARIO_URL]),
        CONSOLIDATED_URL: _urlset(first),
        SECOND_URL: _urlset(second),
    }
    urls = sorted(url for url, _last in first + second)
    return docs, urls


def _simple_docs(*frags: str) -> dict[str, bytes]:
    pairs = [(_act("lei", 2001, frag), "2024-01-01") for frag in frags]
    return {
        INDEX_URL: _index([CONSOLIDATED_URL]),
        CONSOLIDATED_URL: _urlset(pairs),
    }


def _ok(job, canonical: str | None = None) -> ActResult:
    canonical_id = canonical or f"pt:lei:{job.frag_id}:{job.year}:dr{job.frag_id}"
    return ActResult(
        canonical_id=canonical_id,
        region=job.region or "a",
        act_type=job.act_type,
        payload={"canonical_id": canonical_id, "source_url": job.url},
        relations=[],
        normalized_sha256="sha-" + job.frag_id,
        normalized_bytes=10 + int(job.frag_id),
        normalized_relpath=f"acts/{job.frag_id}.json.zst",
    )


def _run(tmp_path: Path, docs: dict[str, bytes], **kwargs):
    client = kwargs.pop("client", None) or FakeClient(docs)
    storage = kwargs.pop("storage", None) or LocalStorage(tmp_path / "raw")
    report = collect_full(
        data_dir=tmp_path / "full",
        client=client,
        storage=storage,
        install_signals=False,
        **kwargs,
    )
    return report, client


def test_region_from_slug_uses_scope_codes():
    assert region_for_slug("lei") == "p"
    assert region_for_slug("portaria") == "p"
    assert region_for_slug("resolucao-assembleia-legislativa-regiao-autonoma-acores") == "a"
    assert region_for_slug("decreto-representante-republica-para-regiao-autonoma-madeira") == "m"
    assert region_for_slug("decreto-legislativo-regional") is None
    assert region_for_slug("decreto-regulamentar-regional") is None


def test_discovery_reads_index_and_numbered_sibling():
    docs, urls = _corpus_docs()
    client = FakeClient(docs)

    def fetch(url: str):
        try:
            return client.fetch_bytes(url)
        except DreError as exc:
            if exc.status in {403, 404}:
                return None
            raise

    first = discover_sitemaps(fetch, index_url=INDEX_URL, consolidated_url=CONSOLIDATED_URL)
    second = discover_sitemaps(fetch, index_url=INDEX_URL, consolidated_url=CONSOLIDATED_URL)
    acts = acts_from_sitemaps(first)
    assert [act["url"] for act in acts] == urls
    assert len(acts) == 6
    by_url = {act["url"]: act["region"] for act in acts}
    assert by_url[_act("lei", 2009, "100")] == "p"
    assert by_url[_act("decreto-legislativo-regional", 2006, "200")] is None
    assert by_url[_act("resolucao-assembleia-legislativa-regiao-autonoma-acores", 2020, "300")] == "a"
    assert by_url[_act("resolucao-assembleia-legislativa-regiao-autonoma-madeira", 2021, "400")] == "m"
    assert discovery_sha256(acts, first) == discovery_sha256(acts_from_sitemaps(second), second)
    assert DIARIO_URL not in client.calls
    assert THIRD_URL in client.calls
    fourth = next_numbered_sitemap_url(THIRD_URL)
    assert fourth not in client.calls
    kinds = {item.url: item.kind for item in first}
    assert kinds[INDEX_URL] == "index"
    assert kinds[CONSOLIDATED_URL] == "urlset"
    assert kinds[SECOND_URL] == "urlset"


def test_checkpoint_directory_is_configurable(tmp_path: Path):
    custom = checkpoint_path("full-corpus", tmp_path / "checkpoints")
    assert custom == tmp_path / "checkpoints" / "full-corpus.json"
    assert checkpoint_path("prototype-3acts") == (
        repo_root() / ".local" / "checkpoints" / "prototype-3acts.json"
    )


def test_default_data_dir_is_gitignored_and_samples_are_protected(tmp_path: Path):
    assert default_data_dir() == repo_root() / ".local" / "full"
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "--", ".local/full/raw/blob.bin"],
        cwd=repo_root(),
        check=False,
    )
    assert ignored.returncode == 0
    assert_safe_output("full-corpus", default_data_dir(), default_data_dir() / "normalized")
    with pytest.raises(ValueError, match="prototype-3acts"):
        collect_full(
            corpus_tag="prototype-3acts",
            data_dir=tmp_path / "full",
            install_signals=False,
            client=FakeClient({}),
            storage=LocalStorage(tmp_path / "raw"),
        )
    with pytest.raises(ValueError, match="citation-sample"):
        assert_safe_output("citation-sample", tmp_path / "full", tmp_path / "normalized")
    with pytest.raises(ValueError, match="contract-gate"):
        assert_safe_output("contract-gate", tmp_path / "full", tmp_path / "normalized")
    with pytest.raises(ValueError, match="data/"):
        collect_full(
            data_dir=tmp_path / "full",
            output_normalized_dir=repo_root() / "data" / "normalized",
            install_signals=False,
            client=FakeClient({}),
            storage=LocalStorage(tmp_path / "raw"),
        )
    with pytest.raises(ValueError, match="gitignored"):
        collect_full(
            data_dir=repo_root() / "full-corpus-out",
            install_signals=False,
            client=FakeClient({}),
            storage=LocalStorage(tmp_path / "raw"),
        )
    assert not (repo_root() / "full-corpus-out").exists()


def test_resume_skips_done_acts_after_interruption(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "legiaudit.collect.full.check_payload",
        lambda payload, relations: _passed(payload),
    )
    docs = _simple_docs("1", "2", "3")
    seen: list[str] = []

    def process(job, ctx):
        seen.append(job.url)
        if job.url.endswith("2001-2"):
            request_stop()
        return _ok(job)

    report, _client = _run(tmp_path, docs, process_act=process)
    assert seen == [_act("lei", 2001, "1"), _act("lei", 2001, "2")]
    assert report["interrupted"] is True
    assert report["done"] == 2
    assert report["pending"] == 1
    assert report["discovered"] == 3

    seen.clear()
    report2, _client2 = _run(tmp_path, docs, process_act=process, resume=True)
    assert seen == [_act("lei", 2001, "3")]
    assert report2["done"] == 3
    assert report2["pending"] == 0
    assert report2["interrupted"] is False
    progress = list((tmp_path / "full" / "progress").glob("*.json"))
    assert all(not path.name.endswith(".tmp") for path in progress)
    assert not list((tmp_path / "full" / "progress").glob("*.tmp"))


def test_failed_act_is_recorded_and_retried_only_on_request(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "legiaudit.collect.full.check_payload",
        lambda payload, relations: _passed(payload),
    )
    docs = _simple_docs("1", "2", "3")
    seen: list[str] = []

    def process(job, ctx):
        seen.append(job.url)
        if job.url.endswith("2001-2"):
            raise RuntimeError("boom")
        return _ok(job)

    report, _client = _run(tmp_path, docs, process_act=process)
    assert seen == [_act("lei", 2001, frag) for frag in ("1", "2", "3")]
    assert report["done"] == 2
    assert report["failed"] == 1
    assert report["pending"] == 0
    failed = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in (tmp_path / "full" / "progress").glob("*.json")
        if path.name != "run.json"
    ]
    reasons = [row["reason"] for row in failed if row["status"] == "failed"]
    assert reasons == ["RuntimeError: boom"]

    seen.clear()
    report2, _client2 = _run(tmp_path, docs, process_act=process, resume=True)
    assert seen == []
    assert report2["failed"] == 1
    assert report2["done"] == 2

    seen.clear()
    report3, _client3 = _run(tmp_path, docs, process_act=process, resume=True, retry_failed=True)
    assert seen == [_act("lei", 2001, "2")]
    assert report3["failed"] == 1
    assert report3["done"] == 2

    def succeed(job, ctx):
        seen.append(job.url)
        return _ok(job)

    seen.clear()
    report4, _client4 = _run(tmp_path, docs, process_act=succeed, resume=True, retry_failed=True)
    assert seen == [_act("lei", 2001, "2")]
    assert report4["done"] == 3
    assert report4["failed"] == 0


def test_error_rate_stops_and_resume_does_not_continue(tmp_path: Path):
    total = MIN_ACTS_BEFORE_STOP + 1
    urls = [_act("lei", 2000, f"{index:02d}") for index in range(1, total + 1)]
    docs = {
        INDEX_URL: _index([CONSOLIDATED_URL]),
        CONSOLIDATED_URL: _urlset([(url, "2024-01-01") for url in urls]),
    }
    seen: list[str] = []

    def process(job, ctx):
        seen.append(job.url)
        return ActResult(
            canonical_id="bad",
            region="p",
            act_type=job.act_type,
            payload={"canonical_id": "bad"},
            relations=[],
            normalized_sha256="bad",
            normalized_bytes=1,
            normalized_relpath="acts/bad.json.zst",
        )

    report, _client = _run(tmp_path, docs, process_act=process)
    assert seen == sorted(urls)[:MIN_ACTS_BEFORE_STOP]
    assert report["hard_stop"] is True
    assert report["done"] == MIN_ACTS_BEFORE_STOP
    assert report["contract_failed"] == MIN_ACTS_BEFORE_STOP
    assert report["pending"] == 1
    assert report["failed"] == 0

    seen.clear()
    report2, _client2 = _run(tmp_path, docs, process_act=process, resume=True)
    assert seen == []
    assert report2["hard_stop"] is True
    assert report2["done"] == MIN_ACTS_BEFORE_STOP


def test_coverage_report_counts_by_region_and_type(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "legiaudit.collect.full.check_payload",
        lambda payload, relations: _passed(payload),
    )
    docs, urls = _corpus_docs()
    seen: list[str] = []

    def process(job, ctx):
        time.sleep(0.01)
        seen.append(job.url)
        if "acores" in job.url:
            raise RuntimeError("regional timeout")
        return _ok(job, canonical=f"id-{job.frag_id}")

    report, client = _run(tmp_path, docs, process_act=process, limit=5)
    assert seen == urls[:5]
    assert report["discovered"] == 6
    assert report["done"] == 4
    assert report["failed"] == 1
    assert report["pending"] == 1
    assert report["contract_failed"] == 0
    assert report["requests_made"] == client.requests_made
    assert report["elapsed_seconds"] > 0
    assert report["eta_seconds"] == pytest.approx(report["elapsed_seconds"] / 5)
    by_region = report["by_region"]
    assert by_region["a"]["decreto-legislativo-regional"] == {"done": 1, "failed": 0, "pending": 0}
    assert by_region["a"]["resolucao-assembleia-legislativa-regiao-autonoma-acores"] == {
        "done": 0,
        "failed": 1,
        "pending": 0,
    }
    assert by_region["p"]["lei"]["done"] == 1
    assert by_region["p"]["decreto"]["done"] == 1
    assert by_region["p"]["portaria"]["done"] == 1
    assert by_region["m"]["resolucao-assembleia-legislativa-regiao-autonoma-madeira"] == {
        "done": 0,
        "failed": 0,
        "pending": 1,
    }
    text = Path(report["coverage_markdown"]).read_text(encoding="utf-8")
    assert "Discovered: 6" in text
    assert "Done: 4" in text
    assert "Failed: 1" in text
    assert "Pending: 1" in text
    manifest = Path(report["normalized_manifest"]).read_text(encoding="utf-8").splitlines()
    assert len(manifest) == 4
    hashes = [json.loads(line)["sha256"] for line in manifest]
    assert hashes == ["sha-100", "sha-200", "sha-500", "sha-600"]
    discovery = json.loads((tmp_path / "full" / "discovery" / "manifest.json").read_text(encoding="utf-8"))
    assert discovery["total"] == 6
    assert discovery["sha256"] == report["discovery_sha256"]
    status = crawl_status(tmp_path / "full")
    assert status["discovered"] == 6
    assert status["done"] == 4
    assert status["failed"] == 1
    assert status["pending"] == 1
    committed = repo_root() / "data" / "normalized" / "acts"
    assert _act("lei", 2009, "100") not in {path.name for path in committed.glob("*")}
    assert not (repo_root() / "data" / "manifests" / "full-corpus.jsonl").exists()


def test_default_processor_keeps_output_and_checkpoint_in_the_data_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    seen: dict[str, Path] = {}
    before = sorted((repo_root() / "data").rglob("*"))

    def fake_one(*args, **kwargs):
        seen["checkpoint"] = kwargs["checkpoint"].path
        seen["normalized_dir"] = kwargs["normalized_dir"]
        raise DreError("planned failure")

    monkeypatch.setattr("legiaudit.collect.full._one_act", fake_one)
    docs, _urls = _corpus_docs()
    report, _client = _run(tmp_path, docs, limit=1)
    assert seen["checkpoint"] == (tmp_path / "full" / "checkpoints" / "full-corpus.json").resolve()
    assert seen["normalized_dir"] == (tmp_path / "full" / "normalized").resolve()
    assert report["failed"] == 1
    assert report["done"] == 0
    assert sorted((repo_root() / "data").rglob("*")) == before


def test_cli_flags_and_status_without_a_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from legiaudit.cli import main

    seen: dict = {}

    def fake(**kwargs):
        seen.update(kwargs)
        return {
            "corpus_tag": kwargs["corpus_tag"],
            "data_dir": str(kwargs["data_dir"]),
            "discovered": 3,
            "done": 1,
            "failed": 0,
            "pending": 2,
            "contract_failed": 0,
            "requests_made": 4,
            "elapsed_seconds": 1.5,
            "eta_seconds": 3.0,
            "hard_stop": False,
            "interrupted": False,
            "discovery_sha256": "abc",
            "coverage_json": "coverage.json",
            "coverage_markdown": "coverage.md",
            "normalized_manifest": "manifest.jsonl",
        }

    monkeypatch.setattr("legiaudit.cli.collect_full", fake)
    code = main(
        [
            "collect-full",
            "--data-dir",
            str(tmp_path),
            "--limit",
            "5",
            "--retry-failed",
            "--no-resume",
            "--corpus-tag",
            "full-corpus",
            "--output-normalized-dir",
            str(tmp_path / "norm"),
        ]
    )
    assert code == 0
    assert seen["limit"] == 5
    assert seen["retry_failed"] is True
    assert seen["resume"] is False
    assert seen["corpus_tag"] == "full-corpus"
    assert seen["output_normalized_dir"] == tmp_path / "norm"
    assert main(["crawl-status", "--data-dir", str(tmp_path / "missing")]) == 1

    def stopped(**kwargs):
        payload = fake(**kwargs)
        payload["hard_stop"] = True
        return payload

    monkeypatch.setattr("legiaudit.cli.collect_full", stopped)
    assert main(["collect-full", "--data-dir", str(tmp_path), "--limit", "1"]) == 1


def _passed(payload: dict):
    from legiaudit.contracts.check import ActCheck

    return ActCheck(str(payload.get("canonical_id") or ""), str(payload.get("source_url") or ""))
