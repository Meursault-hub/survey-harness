"""Regression guard for the hand-rolled paper_card.md parser (src/memory/paper_card.py)
— the trickiest piece of Phase 2's I/O (a custom Markdown layout, not a standard format
library), so it gets its own pytest coverage rather than relying only on
scripts/dev_phase2_run.py's one-off check.
"""
from __future__ import annotations

from pathlib import Path

from src.memory.paper_card import PaperCard, read_paper_card, write_paper_card


def test_tier_a_only_card_roundtrips(tmp_path: Path) -> None:
    card = PaperCard(
        bibkey="roundtrip-tier-a",
        doc_id=None,
        unique_id="u-1",
        title="Some Survey",
        authors=["A. Author"],
        year=2023,
        venue="arXiv",
        source="sciverse_abstract_only",
        evidence_level="abstract_only",
        score=6.0,
        subtopic="Testing",
        relevance_sections=["sec-1"],
        confidence="low",
        design=None,          # exercises the "(none reported)" -> None branch
        key_findings=[],      # exercises the empty-list branch
        limitations="Small sample size.",
    )
    write_paper_card(card, tmp_path)
    assert read_paper_card(card.bibkey, tmp_path) == card


def test_tier_b_card_with_mixed_locators_roundtrips(tmp_path: Path) -> None:
    card = PaperCard(
        bibkey="roundtrip-tier-b",
        doc_id="b" * 64,
        unique_id="u-2",
        title="Some Deep-Dive Paper",
        authors=["B. Author", "C. Author"],
        year=2025,
        venue="NeurIPS",
        source="sciverse_fulltext",
        evidence_level="fulltext",
        score=9.5,
        subtopic="Testing",
        relevance_sections=["sec-1", "sec-2"],
        confidence="high",
        design="Benchmark study.",
        key_findings=["Finding one.", "Finding two."],
        limitations=None,
        core_problem="A problem.",
        method="A method.",
        key_conclusions=[
            {"text": "Conclusion with a locator.", "locator": "page 2, offset 10-20"},
            {"text": "Conclusion without a locator.", "locator": None},
        ],
        relation_to_survey="Answers sec-1's key question.",
        verbatim_quotes=[{"text": "a quoted sentence, with a comma", "locator": "page 3, offset 5-40"}],
    )
    write_paper_card(card, tmp_path)
    assert read_paper_card(card.bibkey, tmp_path) == card
