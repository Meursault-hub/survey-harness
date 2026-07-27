"""Phase 2 dev artifact generator — exercises every src/memory/*.py read/write path
with a real write-then-read-back round trip, per 代码构建计划.md Phase 2. No model calls,
no network — this phase is pure I/O correctness.

Run with: /c/Users/lenovo/.conda/envs/ailab/python.exe scripts/dev_phase2_run.py
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from src.memory.claim_ledger import Claim, append_claim, load_claims_for_section, support_level_breakdown
from src.memory.outline_store import load_outline, save_outline, set_section_status
from src.memory.paper_card import PaperCard, load_papers_index, read_paper_card, write_paper_card
from src.memory.state_log import append_lesson, append_state, load_lessons
from src.memory.word_budget import read_word_budget_csv, uncited_ratio, write_word_budget_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "runs" / "dev-phase2"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 2] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def check_outline_roundtrip() -> None:
    outline = {
        "topic": "Agentic Harnesses for Reliable Scientific Literature Review Generation",
        "perspectives": ["Methodology evolution", "Evaluation benchmarks", "Applications", "Open challenges"],
        "sections": [
            {
                "id": "sec-1",
                "title": "Introduction",
                "key_questions": ["Why does survey generation need a harness, not just a model?"],
                "perspective_tags": ["Methodology evolution"],
                "assigned_paper_ids": [],
                "status": "planned",
                "needs_figure": False,
                "figure_path": None,
                "revision_notes": [],
            },
            {
                "id": "sec-3",
                "title": "Retrieval strategy evolution",
                "key_questions": ["Dense vs hybrid retrieval trade-offs"],
                "perspective_tags": ["Methodology evolution"],
                "assigned_paper_ids": ["p_0007", "p_0012"],
                "status": "planned",
                "needs_figure": True,
                "figure_path": None,
                "revision_notes": [],
            },
        ],
    }
    save_outline(outline, OUT_DIR)
    loaded = load_outline(OUT_DIR)
    roundtrip_ok = loaded == outline

    set_section_status(OUT_DIR, "sec-1", "drafted", note="dev-phase2 smoke test note")
    after_status = load_outline(OUT_DIR)
    status_ok = after_status["sections"][0]["status"] == "drafted"
    note_ok = "dev-phase2 smoke test note" in after_status["sections"][0]["revision_notes"]

    (OUT_DIR / "outline_roundtrip_test.json").write_text(
        json.dumps(
            {
                "original": outline,
                "loaded_before_status_change": loaded,
                "loaded_after_status_change": after_status,
                "roundtrip_equal": roundtrip_ok,
                "status_change_applied": status_ok,
                "revision_note_appended": note_ok,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    log("outline_roundtrip", roundtrip_ok and status_ok and note_ok, f"roundtrip_equal={roundtrip_ok}, status_ok={status_ok}, note_ok={note_ok}")


def check_paper_cards() -> None:
    tier_a_card = PaperCard(
        bibkey="test-bibkey-2024",
        doc_id=None,
        unique_id="sciverse-unique-000001",
        title="A Systematic Literature Review of Retrieval-Augmented Generation",
        authors=["A. Wang", "B. Chen"],
        year=2024,
        venue="arXiv preprint",
        source="sciverse_abstract_only",
        evidence_level="abstract_only",
        score=7.5,
        subtopic="Retrieval strategy evolution",
        relevance_sections=["sec-3"],
        confidence="medium",
        design="Survey methodology over 120 RAG papers, PRISMA-style screening.",
        key_findings=["Hybrid retrieval dominates recent benchmarks.", "Evaluation protocols remain inconsistent across papers."],
        limitations="Abstract-only extraction; full-text nuance not yet verified.",
    )

    tier_b_card = PaperCard(
        bibkey="test-bibkey-tierb-2024",
        doc_id="a" * 64,
        unique_id="sciverse-unique-000002",
        title="Hybrid Dense-Sparse Retrieval for Long-Tail Scientific Queries",
        authors=["C. Zhao"],
        year=2024,
        venue="EMNLP",
        source="sciverse_fulltext",
        evidence_level="fulltext",
        score=9.0,
        subtopic="Retrieval strategy evolution",
        relevance_sections=["sec-3", "sec-5"],
        confidence="high",
        design="Empirical benchmark of dense vs hybrid retrieval on 5 scientific QA datasets.",
        key_findings=["Hybrid retrieval improves recall on long-tail terminology by 12-18%."],
        limitations="Only English-language corpora evaluated.",
        core_problem="Dense retrievers under-recall rare domain-specific terminology.",
        method="Combines a dense bi-encoder with a BM25 sparse index via reciprocal rank fusion.",
        key_conclusions=[
            {"text": "Hybrid retrieval improves long-tail recall by 12-18% over pure dense retrieval.", "locator": "page 4, offset 1200-1350"},
            {"text": "Gains shrink for high-frequency terminology queries.", "locator": None},
        ],
        relation_to_survey="Directly answers sec-3's key question on dense vs hybrid trade-offs.",
        verbatim_quotes=[{"text": "hybrid fusion recovers 15% of recall lost by dense-only retrieval", "locator": "page 5, offset 200-260"}],
    )

    write_paper_card(tier_a_card, OUT_DIR)
    write_paper_card(tier_b_card, OUT_DIR)

    tier_a_roundtrip = read_paper_card(tier_a_card.bibkey, OUT_DIR)
    tier_b_roundtrip = read_paper_card(tier_b_card.bibkey, OUT_DIR)

    tier_a_ok = tier_a_roundtrip == tier_a_card
    tier_b_ok = tier_b_roundtrip == tier_b_card
    log("paper_card_tier_a_roundtrip", tier_a_ok, "" if tier_a_ok else f"got {asdict(tier_a_roundtrip)}")
    log("paper_card_tier_b_roundtrip", tier_b_ok, "" if tier_b_ok else f"got {asdict(tier_b_roundtrip)}")

    index = load_papers_index(OUT_DIR)
    (OUT_DIR / "papers_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    index_ok = (
        "sec-3" in index
        and set(index["sec-3"]) == {"test-bibkey-2024", "test-bibkey-tierb-2024"}
        and index.get("sec-5") == ["test-bibkey-tierb-2024"]
        and index.get("Retrieval strategy evolution") == ["test-bibkey-2024", "test-bibkey-tierb-2024"]
    )
    log("papers_index_inverted_correctly", index_ok, json.dumps(index, ensure_ascii=False))


def check_claims() -> None:
    claim_1 = Claim(
        claim_id="c-001",
        section_id="sec-test",
        claim="Hybrid retrieval improves recall on long-tail scientific terminology.",
        citations=["test-bibkey-tierb-2024"],
        evidence=[{"bibkey": "test-bibkey-tierb-2024", "snippet": "page 4, offset 1200-1350"}],
        support_level="strong",
    )
    claim_2 = Claim(
        claim_id="c-002",
        section_id="sec-test",
        claim="Evaluation protocols for RAG remain inconsistent across the literature.",
        citations=["test-bibkey-2024"],
        evidence=[{"bibkey": "test-bibkey-2024", "snippet": "abstract"}],
        support_level="medium",
    )
    append_claim(claim_1, OUT_DIR)
    append_claim(claim_2, OUT_DIR)

    loaded = load_claims_for_section("sec-test", OUT_DIR)
    roundtrip_ok = loaded == [claim_1, claim_2]
    breakdown = support_level_breakdown(OUT_DIR)
    breakdown_ok = breakdown["strong"] == 0.5 and breakdown["medium"] == 0.5

    log("claims_roundtrip", roundtrip_ok, f"loaded {len(loaded)} claims")
    log("claims_support_level_breakdown", breakdown_ok, json.dumps(breakdown))


def check_word_budget() -> None:
    rows = [
        {"bibkey": "test-bibkey-2024", "section_id": "sec-3", "target_words": 90},
        {"bibkey": "test-bibkey-tierb-2024", "section_id": "sec-3", "target_words": 150},
        {"bibkey": None, "section_id": "sec-3", "target_words": 0},
    ]
    path = write_word_budget_csv(rows, OUT_DIR)
    loaded = read_word_budget_csv(path)
    roundtrip_ok = loaded == rows

    # Only test-bibkey-2024 was actually cited -> the tierb one should show up as uncited.
    ratio = uncited_ratio(rows, used_bibkeys={"test-bibkey-2024"})
    ratio_ok = abs(ratio - 0.5) < 1e-9

    log("word_budget_csv_roundtrip", roundtrip_ok, f"loaded={loaded}")
    log("word_budget_uncited_ratio", ratio_ok, f"ratio={ratio}")


def check_state_and_lessons() -> None:
    append_state(OUT_DIR, "Researcher(sec-3)", "complete, 2 papers ingested, 0 fell back to abstract-only", "Writer(sec-3)")
    append_state(OUT_DIR, "Writer(sec-3)", "complete, 1 section drafted", "Verifier(sec-3)")
    state_text = (OUT_DIR / "STATE.md").read_text(encoding="utf-8")
    lines = [line for line in state_text.splitlines() if line.strip()]
    state_ok = len(lines) == 2 and all(line.startswith("[") and "Stage=" in line and "; next:" in line for line in lines)
    log("state_md_two_entries", state_ok, f"{len(lines)} line(s)")

    # Exercise append_lesson/load_lessons against a throwaway dir, NOT the real
    # hand-curated repo-root LESSONS.md.
    lessons_dev_dir = OUT_DIR / "lessons_roundtrip"
    lessons_dev_dir.mkdir(parents=True, exist_ok=True)
    (lessons_dev_dir / "LESSONS.md").write_text("# LESSONS.md (throwaway test copy)\n", encoding="utf-8")
    append_lesson(lessons_dev_dir, "dev-phase2 smoke test lesson one")
    append_lesson(lessons_dev_dir, "dev-phase2 smoke test lesson two")
    lessons_text = load_lessons(lessons_dev_dir)
    lessons_ok = "smoke test lesson one" in lessons_text and "smoke test lesson two" in lessons_text
    log("lessons_append_and_load", lessons_ok)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    check_outline_roundtrip()
    check_paper_cards()
    check_claims()
    check_word_budget()
    check_state_and_lessons()

    success = all(c["ok"] for c in checks.values())
    (OUT_DIR / "phase2_log.json").write_text(
        json.dumps(
            {
                "phase": 2,
                "timestamp_note": f"time.time()={time.time()}",
                "inputs_summary": "outline/paper_card/claim_ledger/word_budget/state_log round-trip checks",
                "outputs_summary": checks,
                "success": success,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[Phase 2] all checks complete, success={success}")


if __name__ == "__main__":
    main()
