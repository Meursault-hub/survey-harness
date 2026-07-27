"""Stage 4: Verifier — runs per-section as soon as Writer produces it (pipeline, not
barrier). See 设计框架.md §3.2 Stage 4, §18.3. Loads the survey-validation-gates skill.
"""
from __future__ import annotations

from typing import Any


async def verify_section(
    section_markdown: str,
    claim_ledger_entries: list[dict[str, Any]],
    refs_bib_keys: set[str],
) -> dict[str, Any]:
    """a) citation check: every \\cite{key} in refs.bib + claim support level
    (strong/medium/weak/unsupported); b) coverage check: missing subtopics, skewed
    year/venue distribution; c) redundancy check: n-gram overlap across sections.
    Returns a punch list; §3.2 Stage 4 caps re-drafting at 2 rounds (loop-until-dry)."""
    raise NotImplementedError


def check_citation_utilization(word_budget_rows: list[dict[str, Any]], used_bibkeys: set[str]) -> float:
    """§18.3: fraction of target_words>0 rows whose bibkey was never cited. Feeds
    report.json's citation-utilization metric (§9.2); >15% triggers a revision pass."""
    raise NotImplementedError
