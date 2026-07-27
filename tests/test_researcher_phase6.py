from __future__ import annotations

import asyncio
from pathlib import Path

from src.agents.researcher import build_paper_card
from src.memory.paper_card import read_paper_card
from src.tools.memory_tools import save_paper_card


def _paper(tier_b: bool = False) -> dict:
    return {
        "bibkey": "world-models-test-2026-abcdef",
        "doc_id": "a" * 64,
        "title": "World Models Test Paper",
        "abstract": "This paper studies world models for long-horizon planning in embodied agents.",
        "authors": ["A. Author"],
        "year": 2026,
        "score": 8.5,
        "subtopic": "planning",
        "selected_section_ids": ["sec-4"],
        "tier_b_promoted": tier_b,
        "extraction": {
            "design": "A model-based reinforcement learning study.",
            "key_findings": ["World models improve planning efficiency."],
            "limitations": "Small benchmark set.",
        },
    }


def _outline() -> dict:
    return {"sections": [{"id": "sec-4", "title": "Integration with Reinforcement Learning and Planning"}]}


def test_save_paper_card_writes_valid_card(tmp_path: Path) -> None:
    result = asyncio.run(
        save_paper_card(
            {
                "bibkey": "saved-card",
                "title": "Saved Card",
                "evidence_level": "abstract_only",
                "source": "sciverse_abstract_only",
                "design": "Design.",
                "key_findings": ["Finding."],
                "limitations": "Limit.",
            },
            tmp_path,
        )
    )
    assert result["ok"] is True
    assert read_paper_card("saved-card", tmp_path).title == "Saved Card"


def test_build_paper_card_can_degrade_tier_b_without_fulltext(tmp_path: Path) -> None:
    status = asyncio.run(
        build_paper_card(
            _paper(tier_b=True),
            _outline(),
            tmp_path,
            tier_b_doc_ids={"a" * 64},
            enable_fulltext=False,
        )
    )
    card = read_paper_card("world-models-test-2026-abcdef", tmp_path)
    assert status["evidence_level"] == "abstract_only"
    assert card.degradation_reason == "fulltext disabled for this Phase 6 run"
    assert card.relevance_sections == ["sec-4"]
    assert card.key_findings == ["World models improve planning efficiency."]
