"""word_budget.csv generation/checking — ensures the ~100-150 selected references are
actually cited, not just selected. See 设计框架.md §18.3.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Any

_FIELDNAMES = ("bibkey", "section_id", "target_words")


def generate_word_budget(outline: dict[str, Any], selected_papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministic (non-LLM) allocation: rows of {bibkey, section_id, target_words}.
    Empty bibkey rows represent non-cited transition/summary text. Total per section
    scales with config/scale_tiers.yaml's target_words for the active tier.

    Emergency Phase 7 version: allocate each selected paper to one best matching
    outline section, then add transition rows. This prioritizes broad citation use and
    avoids repeated discussion of the same paper across many sections."""
    sections = outline.get("sections", [])
    section_ids = [section["id"] for section in sections]
    if not section_ids:
        return []

    section_load: dict[str, int] = dict.fromkeys(section_ids, 0)
    by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    section_set = set(section_ids)

    for paper in sorted(selected_papers, key=lambda p: (p.get("tier_b_promoted") is True, p.get("final_score", 0)), reverse=True):
        candidates = [
            sid for sid in (paper.get("selected_section_ids") or paper.get("source_section_ids") or [])
            if sid in section_set
        ]
        if not candidates:
            candidates = section_ids
        best_section = min(candidates, key=lambda sid: section_load.get(sid, 0))
        by_section[best_section].append(paper)
        section_load[best_section] = section_load.get(best_section, 0) + 1

    rows: list[dict[str, Any]] = []
    for section in sections:
        section_id = section["id"]
        papers = sorted(
            by_section.get(section_id, []),
            key=lambda p: (p.get("tier_b_promoted") is True, p.get("final_score", 0)),
            reverse=True,
        )
        # Conclusion/opening sections need transition prose even when citations are
        # sparse; concrete evidence rows use compact targets to keep model output within
        # a realistic emergency draft length.
        rows.append({"bibkey": None, "section_id": section_id, "target_words": 180})
        for paper in papers:
            target_words = 170 if paper.get("tier_b_promoted") else 110
            rows.append({"bibkey": paper["bibkey"], "section_id": section_id, "target_words": target_words})
    return rows


def write_word_budget_csv(rows: list[dict[str, Any]], run_dir: Path) -> Path:
    path = run_dir / "word_budget.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "bibkey": row.get("bibkey") or "",
                    "section_id": row["section_id"],
                    "target_words": row["target_words"],
                }
            )
    return path


def read_word_budget_csv(path: Path) -> list[dict[str, Any]]:
    """Not in the original §19 signature list — added in Phase 2 so callers (and the
    round-trip test) can read back what write_word_budget_csv produced without
    re-implementing csv.DictReader at every call site."""
    with open(path, encoding="utf-8", newline="") as f:
        return [
            {
                "bibkey": row["bibkey"] or None,
                "section_id": row["section_id"],
                "target_words": int(row["target_words"]),
            }
            for row in csv.DictReader(f)
        ]


def uncited_ratio(rows: list[dict[str, Any]], used_bibkeys: set[str]) -> float:
    """§18.3 / §9.2: fraction of target_words>0 rows never cited in the final draft."""
    targeted = [r for r in rows if r.get("bibkey") and r.get("target_words", 0) > 0]
    if not targeted:
        return 0.0
    uncited = [r for r in targeted if r["bibkey"] not in used_bibkeys]
    return len(uncited) / len(targeted)
