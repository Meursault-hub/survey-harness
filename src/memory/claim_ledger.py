"""claims/{section_id}.jsonl read/write — the explicit evidence-traceability chain. See
设计框架.md §5.5: sentence -> claim_id -> bibkey -> paper_card -> evidence snippet.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

_SUPPORT_LEVELS = ("strong", "medium", "weak", "unsupported")


@dataclass
class Claim:
    claim_id: str
    section_id: str
    claim: str
    citations: list[str]                 # bibkeys
    evidence: list[dict]                 # [{bibkey, snippet}]
    support_level: Literal["strong", "medium", "weak", "unsupported"]


def _claims_path(section_id: str, run_dir: Path) -> Path:
    return run_dir / "claims" / f"{section_id}.jsonl"


def append_claim(claim: Claim, run_dir: Path) -> None:
    path = _claims_path(claim.section_id, run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(claim), ensure_ascii=False) + "\n")


def load_claims_for_section(section_id: str, run_dir: Path) -> list[Claim]:
    path = _claims_path(section_id, run_dir)
    if not path.exists():
        return []
    claims = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                claims.append(Claim(**json.loads(line)))
    return claims


def support_level_breakdown(run_dir: Path) -> dict[str, float]:
    """Fraction of claims at each support_level across the whole run — feeds
    report.json's "证据支持率" metric (设计框架.md §9.2)."""
    counts = dict.fromkeys(_SUPPORT_LEVELS, 0)
    total = 0
    claims_dir = run_dir / "claims"
    if claims_dir.exists():
        for path in sorted(claims_dir.glob("*.jsonl")):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    level = json.loads(line)["support_level"]
                    counts[level] = counts.get(level, 0) + 1
                    total += 1
    if total == 0:
        return {level: 0.0 for level in _SUPPORT_LEVELS}
    return {level: count / total for level, count in counts.items()}
