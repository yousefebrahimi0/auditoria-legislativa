#!/usr/bin/env python3
"""Lean source guard, axiom audit and corpus-hash staleness gate.

Stdlib only, so the Lean CI job does not install the Python project.
A Lean result whose manifest hash does not match the frozen corpus does not count.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEAN = ROOT / "lean"
MANIFEST = ROOT / "data" / "manifests" / "prototype-3acts.jsonl"
LOCK = LEAN / "corpus.lock.json"
CORPUS_HASH = LEAN / "AuditoriaLegislativa" / "CorpusHash.lean"
RELEASE_HASH = LEAN / "AuditoriaLegislativa" / "ReleaseHash.lean"
RELEASE_SUMS = ROOT / "corpus" / "releases" / "2026-12-17" / "SHA256SUMS"

BANNED = re.compile(r"\b(sorry|axiom|native_decide|admit)\b")
UNSAFE = re.compile(r"\bunsafe\b")
ALLOWED_AXIOMS = {
    "propext",
    "Classical.choice",
    "Quot.sound",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--guard", action="store_true")
    parser.add_argument("--axioms", action="store_true")
    parser.add_argument("--staleness", action="store_true")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    run_all = args.all or not (args.guard or args.axioms or args.staleness)
    failed = False
    if run_all or args.guard:
        failed = _guard() or failed
    if run_all or args.staleness:
        failed = _staleness() or failed
    if run_all or args.axioms:
        failed = _axioms() or failed
    return 1 if failed else 0


def _guard() -> bool:
    failed = False
    files = sorted(LEAN.rglob("*.lean"))
    if not files:
        print("no Lean sources", file=sys.stderr)
        return True
    for path in files:
        text = path.read_text(encoding="utf-8")
        for pattern, label in ((BANNED, "banned"), (UNSAFE, "unsafe")):
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                print(f"{label}: {path.relative_to(ROOT)}:{line}: {match.group(0)}", file=sys.stderr)
                failed = True
    if not failed:
        print(f"source guard ok ({len(files)} files)")
    return failed


def _staleness() -> bool:
    if not MANIFEST.is_file() or not LOCK.is_file() or not CORPUS_HASH.is_file():
        print("staleness gate: missing manifest, lock or CorpusHash.lean", file=sys.stderr)
        return True
    digest = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    lean_text = CORPUS_HASH.read_text(encoding="utf-8")
    problems = []
    if lock.get("manifest_sha256") != digest:
        problems.append("corpus.lock.json does not match the manifest bytes")
    if lock.get("corpus_tag") != "prototype-3acts":
        problems.append("corpus tag is not prototype-3acts")
    if digest not in lean_text or "prototype-3acts" not in lean_text:
        problems.append("CorpusHash.lean does not record the manifest hash")
    if problems:
        for problem in problems:
            print(f"stale: {problem}", file=sys.stderr)
        print("a Lean result from this tree does not count", file=sys.stderr)
        return True
    print(f"staleness gate ok ({digest})")
    return _release_staleness()


def _release_staleness() -> bool:
    """The numbering shard must name the frozen release checksum file."""
    if not RELEASE_SUMS.is_file() or not RELEASE_HASH.is_file():
        print("staleness gate: missing frozen SHA256SUMS or ReleaseHash.lean", file=sys.stderr)
        return True
    digest = hashlib.sha256(RELEASE_SUMS.read_bytes()).hexdigest()
    text = RELEASE_HASH.read_text(encoding="utf-8")
    if digest not in text or "2026-12-17" not in text:
        print("stale: ReleaseHash.lean does not record SHA256SUMS", file=sys.stderr)
        print("a Lean numbering result from this tree does not count", file=sys.stderr)
        return True
    print(f"release staleness gate ok ({digest})")
    return False


def _axioms() -> bool:
    log = _lake_print_axioms()
    if log is None:
        return True
    used = set(re.findall(r"\[([^\]]*)\]", log))
    names: set[str] = set()
    for group in used:
        for part in group.split(","):
            part = part.strip()
            if part:
                names.add(part)
    # Also accept the 'depends on axioms: name' spelling.
    names.update(re.findall(r"depends on axioms: ([A-Za-z0-9_.]+)", log))
    extra = sorted(names - ALLOWED_AXIOMS)
    if extra:
        print("axiom audit rejected: " + ", ".join(extra), file=sys.stderr)
        print(log)
        return True
    if "fault_list_exact" not in log:
        print("axiom audit did not print fault_list_exact", file=sys.stderr)
        print(log)
        return True
    if "numbering_faults_exact" not in log:
        print("axiom audit did not print numbering_faults_exact", file=sys.stderr)
        print(log)
        return True
    print("axiom audit ok")
    print(log.strip())
    return False


def _lake_print_axioms() -> str | None:
    try:
        completed = subprocess.run(
            ["lake", "env", "lean", "AuditoriaLegislativa/AxiomAudit.lean"],
            cwd=LEAN,
            check=False,
            text=True,
            capture_output=True,
        )
    except FileNotFoundError:
        print("lake is not on PATH", file=sys.stderr)
        return None
    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        print(output, file=sys.stderr)
        print(f"lean exited {completed.returncode}", file=sys.stderr)
        return None
    return output


if __name__ == "__main__":
    raise SystemExit(main())
