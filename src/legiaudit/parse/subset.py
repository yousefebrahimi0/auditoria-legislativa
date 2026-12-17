"""Deterministic act subset for the Phase 3 CI job.

The predicate is a hash of the canonical id. It does not look at article text,
so the same release always selects the same acts.
"""

from __future__ import annotations

import hashlib

CI_SEED = b"legiaudit-phase3-ci-v1\n"
# About twenty acts out of the 6,099-act release.
CI_MODULUS = 300


def in_ci_subset(canonical_id: str, *, modulus: int = CI_MODULUS) -> bool:
    digest = hashlib.sha256(CI_SEED + canonical_id.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % modulus == 0
