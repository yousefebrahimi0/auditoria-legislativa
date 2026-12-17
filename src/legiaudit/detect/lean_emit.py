"""Write the small Lean shard that proves a frozen numbering-fault list.

The shard is generated from the frozen release. Bodies with more than 25 articles
are left as candidates: ``decide`` on a long list blows the recursion limit, the
same limit the prototype shard already documents. A handful of clean bodies are
included so a new fault in them fails the proof.
"""

from __future__ import annotations

import json
from pathlib import Path

from legiaudit.detect.numbering import numbering_rows
from legiaudit.detect.numbering_rules import article_faults
from legiaudit.parse.release_io import iter_members

_MAX_ARTICLES = 25
_FAULTY = 8
_CLEAN = 4


def scan_bodies(release_dir: Path) -> list[dict]:
    found: list[dict] = []
    for _name, payload in iter_members(release_dir, "acts/"):
        act = json.loads(payload)
        grouped = numbering_rows(act)
        numbers_by_body = {key: {int(row["number"]) for row in value} for key, value in grouped.items()}
        for body_id, rows in grouped.items():
            if not rows or len(rows) > _MAX_ARTICLES:
                continue
            structural = [
                {"number": row["number"], "suffix": row["suffix"], "revoked": row["revoked"]} for row in rows
            ]
            elsewhere: set[int] = set()
            for other_id, numbers in numbers_by_body.items():
                if other_id != body_id:
                    elsewhere |= numbers
            faults = article_faults(rows, occupied_elsewhere=elsewhere)
            # Lean sees only number, suffix and revoked. Skip a body whose text or
            # another body removes a gap, so the proved list is the kernel list.
            if faults != article_faults(structural):
                continue
            found.append(
                {
                    "canonical_id": str(act.get("canonical_id")),
                    "body_id": body_id,
                    "rows": [
                        {"n": int(row["number"]), "suf": str(row.get("suffix") or ""), "rev": bool(row.get("revoked"))}
                        for row in rows
                    ],
                    "faults": faults,
                }
            )
    return found


def select_bodies(bodies: list[dict], *, faulty: int = _FAULTY, clean: int = _CLEAN) -> list[dict]:
    bad = [item for item in bodies if item["faults"]]
    quiet = [item for item in bodies if not item["faults"] and item["rows"]]
    bad.sort(key=lambda item: (item["canonical_id"], item["body_id"]))
    quiet.sort(key=lambda item: (item["canonical_id"], item["body_id"]))
    # Spread the faulty sample across the sorted list so one act does not fill it.
    step = max(1, len(bad) // faulty) if bad else 1
    picked_bad = bad[::step][:faulty]
    return picked_bad + quiet[:clean]


def render_shard(bodies: list[dict], release_sha: str) -> str:
    blocks = []
    claims: list[str] = []
    for index, body in enumerate(bodies):
        name = _lean_name(body["canonical_id"], body["body_id"])
        rows = ", ".join(
            f"⟨{row['n']}, {json.dumps(row['suf'])}, {str(row['rev']).lower()}⟩" for row in body["rows"]
        )
        blocks.append(f"def body{index}Name : String := {json.dumps(name)}")
        blocks.append(f"def body{index} : List AuditoriaLegislativa.Numbering.Row := [{rows}]")
        for fault in body["faults"]:
            claims.append(f"{name}|{fault}")
    joined = "\n\n".join(blocks)
    theorems = []
    conjuncts = []
    for index, body in enumerate(bodies):
        faults = body["faults"]
        if faults:
            literal = "[\n  " + ",\n  ".join(json.dumps(item) for item in faults) + "\n]"
        else:
            literal = "[]"
        prop = (
            f"AuditoriaLegislativa.Kernel.faultListExact {literal} "
            f"(AuditoriaLegislativa.Numbering.faultsOf body{index})"
        )
        theorems.append(f"theorem body{index}_exact :\n    {prop} := by\n  decide")
        conjuncts.append((f"body{index}_exact", prop))
    if not conjuncts:
        statement = "True"
        proof = "True.intro"
    else:
        statement = conjuncts[-1][1]
        proof = conjuncts[-1][0]
        for name, prop in reversed(conjuncts[:-1]):
            statement = f"({prop}) ∧ {statement}"
            proof = f"And.intro {name} ({proof})"
    theorem_block = "\n\n".join(theorems)
    return f"""import AuditoriaLegislativa.Numbering

namespace AuditoriaLegislativa.Acts.Numbering

/-!
Generated from frozen corpus release sha256 {release_sha}.
Do not edit by hand. Regenerate with ``legiaudit detect --emit-lean``.
Each row is ``(number, suffix, revoked)``. Revoked rows still occupy the number.
Each body is proved on its own. One `decide` over every body at once exceeds
the reducer. `proven in Lean` means this list matches the kernel.
-/

{joined}

{theorem_block}

theorem numbering_faults_exact : {statement} := {proof}

end AuditoriaLegislativa.Acts.Numbering
"""


def proof_keys(bodies: list[dict]) -> set[str]:
    keys = set()
    for body in bodies:
        for fault in body["faults"]:
            keys.add(f"{body['canonical_id']}|{body['body_id']}|{fault}")
    return keys


def _lean_name(canonical_id: str, body_id: str) -> str:
    safe = canonical_id.replace("|", "/")
    return f"{safe}|{body_id}"
