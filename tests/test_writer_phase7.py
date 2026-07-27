from __future__ import annotations

from src.agents.writer import extract_used_bibkeys, inject_missing_citations, summarize_paper_card, validate_writer_output
from src.memory.paper_card import PaperCard
from src.memory.word_budget import generate_word_budget


def test_generate_word_budget_assigns_each_paper_once() -> None:
    outline = {"sections": [{"id": "sec-1"}, {"id": "sec-2"}]}
    selected = [
        {"bibkey": "a", "selected_section_ids": ["sec-1"], "tier_b_promoted": True, "final_score": 0.9},
        {"bibkey": "b", "selected_section_ids": ["sec-1"], "tier_b_promoted": False, "final_score": 0.8},
        {"bibkey": "c", "selected_section_ids": ["sec-2"], "tier_b_promoted": False, "final_score": 0.7},
    ]
    rows = generate_word_budget(outline, selected)
    assigned = [r["bibkey"] for r in rows if r.get("bibkey")]
    assert sorted(assigned) == ["a", "b", "c"]
    assert {r["section_id"] for r in rows} == {"sec-1", "sec-2"}


def test_extract_used_bibkeys_handles_grouped_citations() -> None:
    markdown = r"Dreamer uses latent dynamics \cite{dreamer}. Later work compares variants \citep{a,b, c}."
    assert extract_used_bibkeys(markdown) == ["dreamer", "a", "b", "c"]


def test_validate_writer_output_reports_unknown_bibkeys() -> None:
    output = {
        "markdown": r"A claim \cite{known,unknown}.",
        "claims": [{"claim": "A claim", "citations": ["known"], "support_level": "medium"}],
        "used_bibkeys": ["known"],
    }
    result = validate_writer_output(output, "sec-1", {"known"})
    assert result["used_bibkeys"] == ["known", "unknown"]
    assert result["unknown_bibkeys"] == ["unknown"]


def test_validate_writer_output_repairs_minor_citation_key_typo() -> None:
    output = {
        "markdown": r"A claim \\cite{transdreamer-reinforcement-learning-with-2022-caaaebe}.",
        "claims": [],
        "used_bibkeys": [],
    }
    result = validate_writer_output(
        output,
        "sec-2",
        {"transdreamer-reinforcement-learning-with-2022-caaebe"},
    )
    assert result["unknown_bibkeys"] == []
    assert result["used_bibkeys"] == ["transdreamer-reinforcement-learning-with-2022-caaebe"]


def test_inject_missing_citations_uses_reported_bibkeys() -> None:
    markdown = "First claim. Second claim. Third claim."
    repaired = inject_missing_citations(markdown, ["a", "b"])
    assert r"\cite{a}" in repaired
    assert r"\cite{b}" in repaired


def test_summarize_paper_card_is_compact() -> None:
    card = PaperCard(
        bibkey="paper",
        doc_id="a" * 64,
        unique_id=None,
        title="Paper",
        authors=[],
        year=2026,
        venue=None,
        source="sciverse_abstract_only",
        evidence_level="abstract_only",
        score=8.0,
        subtopic="planning",
        relevance_sections=["sec-1"],
        design="x" * 500,
        key_findings=["finding one", "finding two", "finding three", "finding four"],
        limitations="limit",
    )
    summary = summarize_paper_card(card)
    assert summary["bibkey"] == "paper"
    assert len(summary["design"]) <= 320
    assert len(summary["key_findings"]) == 3
