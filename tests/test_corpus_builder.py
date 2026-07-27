from __future__ import annotations

from src.agents.corpus_builder import compute_final_score, dedupe_candidates, select_corpus


def _candidate(doc_id: str, title: str, score: float, section_id: str, subtopic: str = "latent dynamics") -> dict:
    return {
        "doc_id": doc_id,
        "title": title,
        "abstract": f"Abstract for {title}",
        "year": 2024,
        "citation_count": 25,
        "influential_citation_count": 3,
        "source_section_ids": [section_id],
        "score": score,
        "ai_relevance_score": score,
        "subtopic": subtopic,
        "extraction": {"design": "design", "key_findings": ["finding"], "limitations": "limits"},
    }


def test_dedupe_candidates_merges_exact_doi_and_fuzzy_title() -> None:
    rows = [
        {"doc_id": "a", "doi": "10.1/ABC", "title": "Dreamer World Models", "abstract": "short", "source_section_ids": ["sec-1"]},
        {"doc_id": "b", "doi": "10.1/abc", "title": "Dreamer World Models Extended", "abstract": "longer abstract", "source_section_ids": ["sec-2"]},
        {"doc_id": "c", "title": "Dreamer: World Models for Control", "abstract": "x", "source_section_ids": ["sec-3"]},
        {"doc_id": "d", "title": "Dreamer World Models for Control", "abstract": "y", "source_section_ids": ["sec-4"]},
    ]
    deduped = dedupe_candidates(rows)
    assert len(deduped) == 2
    assert set(deduped[0]["source_section_ids"]) == {"sec-1", "sec-2"}
    assert set(deduped[1]["source_section_ids"]) == {"sec-3", "sec-4"}


def test_compute_final_score_prefers_relevant_recent_cited_paper() -> None:
    strong = _candidate("a" * 64, "Strong", 9.0, "sec-1")
    weak = _candidate("b" * 64, "Weak", 3.0, "sec-1")
    weak["year"] = 2005
    weak["citation_count"] = 0
    assert compute_final_score(strong) > compute_final_score(weak)


def test_select_corpus_assigns_sections_and_promotes_tier_b() -> None:
    outline = {
        "sections": [
            {"id": "sec-1", "title": "One"},
            {"id": "sec-2", "title": "Two"},
        ]
    }
    scored = [
        _candidate("a" * 64, "Paper A", 9.0, "sec-1", "rssm"),
        _candidate("b" * 64, "Paper B", 8.5, "sec-1", "transformer"),
        _candidate("c" * 64, "Paper C", 7.0, "sec-2", "robotics"),
        _candidate("d" * 64, "Paper D", 6.5, "sec-2", "benchmarks"),
    ]
    tier = {
        "refs_per_section": [1, 2],
        "target_references": [3, 4],
        "tier_b_deep_dive_papers": [1, 2],
        "scoring": {"tier_b_promotion_min_score": 8},
    }
    result = select_corpus(scored, outline, tier)
    assert len(result["selected_papers"]) >= 3
    assert len(result["tier_b_promotion_list"]) >= 1
    assert result["section_assignments"]["sec-1"]
    assert result["section_assignments"]["sec-2"]
