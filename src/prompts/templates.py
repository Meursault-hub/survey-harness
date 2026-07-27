"""User/task prompt builders — the dynamic half of every prompt (system prompts in this
directory's *_system.md files are static and loaded verbatim by context_builder.py).

Each function returns the *task* message content only. context_builder.build_messages()
is responsible for prepending constitution.md + the role's system prompt + the loaded
skill body (§2.4/§2.5, §6.1) ahead of whatever these functions return — keep that
ordering append-only so the prompt-cache experiment in 设计框架.md §2.4 stays valid.

See ../../../prompt设计.md for the full design rationale, one example instantiation per
function, and the output schema each corresponding system prompt expects back.
"""
from __future__ import annotations

import json
from typing import Any


def planner_intake_task(raw_topic: str, overrides: dict[str, Any] | None = None) -> str:
    overrides = overrides or {}
    fallback_note = (
        ""
        if raw_topic.strip()
        else (
            "\n\nNo topic was provided. Use this project's real target topic instead: "
            '"World Models" (设计框架.md §3.5).'
        )
    )
    return (
        f"Raw user input: {raw_topic!r}\n"
        f"User-specified overrides (may be empty): {json.dumps(overrides, ensure_ascii=False)}"
        f"{fallback_note}\n\n"
        "Produce the intake.json object now."
    )


def planner_outline_task(intake: dict[str, Any], tier_config: dict[str, Any]) -> str:
    return (
        f"intake.json:\n{json.dumps(intake, ensure_ascii=False, indent=2)}\n\n"
        f"Active scale tier config (config/scale_tiers.yaml):\n"
        f"{json.dumps(tier_config, ensure_ascii=False, indent=2)}\n\n"
        "Produce the outline.json object now, sized to this tier's target_sections range."
    )


def planner_outline_revision_task(
    intake: dict[str, Any], current_outline: dict[str, Any], user_feedback: str
) -> str:
    """Plan-mode revision path (设计框架.md §3.4) — only used in interactive mode."""
    return (
        f"Current outline.json:\n{json.dumps(current_outline, ensure_ascii=False, indent=2)}\n\n"
        f"User feedback on this outline: {user_feedback!r}\n\n"
        "Revise the outline to address this feedback. Keep sections that weren't "
        "commented on unchanged. Return the full revised outline.json."
    )


def corpus_builder_scoring_batch_task(
    topic: str, must_cover: list[str], target_subtopics: tuple[int, int],
    batch: list[dict[str, Any]],
) -> str:
    paper_lines = "\n".join(
        f"{i+1}. doc_id={p['doc_id']}\n   title: {p['title']}\n   abstract: {p['abstract']}"
        for i, p in enumerate(batch)
    )
    return (
        f"Survey topic: {topic}\n"
        f"must_cover subtopics (hints, not exhaustive): {must_cover}\n"
        f"Target subtopic cluster count for the whole corpus: {target_subtopics[0]}-{target_subtopics[1]}\n\n"
        f"Batch of {len(batch)} candidate papers:\n{paper_lines}\n\n"
        "Score and extract every paper above. Keep extraction concise: design <= 25 words, "
        "each key_findings item <= 18 words, limitations <= 25 words. Return the JSON array now."
    )


def researcher_deep_dive_task(paper: dict[str, Any], section: dict[str, Any]) -> str:
    return (
        f"Paper to deep-dive: bibkey={paper['bibkey']}, doc_id={paper.get('doc_id')}, "
        f"title={paper['title']!r}\n"
        f"Assigned section: {section['id']} — {section['title']}\n"
        f"Section key_questions: {section['key_questions']}\n\n"
        "Read this paper's full text (tools available) and produce the extended "
        "paper_card fields via save_paper_card."
    )


def writer_section_task(
    section: dict[str, Any],
    paper_cards: list[dict[str, Any]],
    word_budget_rows: list[dict[str, Any]],
    previous_section_summary: str,
) -> str:
    cards_json = json.dumps(paper_cards, ensure_ascii=False, indent=2)
    budget_json = json.dumps(word_budget_rows, ensure_ascii=False, indent=2)
    return (
        f"Section to draft: {section['id']} — {section['title']}\n"
        f"Key questions: {section['key_questions']}\n\n"
        f"Relevant paper cards ({len(paper_cards)}):\n{cards_json}\n\n"
        f"Word budget for this section:\n{budget_json}\n\n"
        f"Previous section summary (~200 words, for continuity): {previous_section_summary!r}\n\n"
        "Draft this section now. Return the JSON object (markdown + claims + used_bibkeys)."
    )


def writer_abstract_task(topic: str, all_section_summaries: list[str]) -> str:
    joined = "\n".join(f"- {s}" for s in all_section_summaries)
    return (
        f"Survey topic: {topic}\n\n"
        f"Summaries of all drafted sections:\n{joined}\n\n"
        "Write the Abstract now: a single paragraph, 200-250 words, structured as "
        "background -> key trends/findings -> challenges -> outlook."
    )


def verifier_claim_task(claim: dict[str, Any], evidence_snippets: list[dict[str, Any]]) -> str:
    return (
        f"Claim: {claim['claim']!r}\n"
        f"Cited bibkeys: {claim['citations']}\n\n"
        f"Evidence snippets:\n{json.dumps(evidence_snippets, ensure_ascii=False, indent=2)}\n\n"
        "Judge this claim now."
    )


def verifier_coverage_task(
    outline: dict[str, Any], section_summaries: dict[str, str], subtopic_distribution: dict[str, int]
) -> str:
    return (
        f"outline.json:\n{json.dumps(outline, ensure_ascii=False, indent=2)}\n\n"
        f"Drafted section summaries:\n{json.dumps(section_summaries, ensure_ascii=False, indent=2)}\n\n"
        f"Corpus subtopic distribution (subtopic -> paper count):\n"
        f"{json.dumps(subtopic_distribution, ensure_ascii=False, indent=2)}\n\n"
        "Review coverage now."
    )


def editor_latex_fix_task(error_lines: list[str], tex_snippet: str) -> str:
    return (
        f"Compile error lines:\n" + "\n".join(error_lines) + "\n\n"
        f"Relevant .tex snippet:\n```tex\n{tex_snippet}\n```\n\n"
        "Propose the minimal patch now."
    )


def capability_gap_report_task(
    eval_log_summary: dict[str, Any],
    report_json: dict[str, Any],
    lessons_md: str,
    pre_registered_hypotheses: list[str],
) -> str:
    return (
        f"eval_log.jsonl summary (from scripts/analyze_eval_log.py):\n"
        f"{json.dumps(eval_log_summary, ensure_ascii=False, indent=2)}\n\n"
        f"report.json (output quality metrics):\n{json.dumps(report_json, ensure_ascii=False, indent=2)}\n\n"
        f"LESSONS.md (recorded incidents, may be empty): {lessons_md!r}\n\n"
        f"Pre-registered hypotheses from 资料.md §2.4:\n"
        + "\n".join(f"- {h}" for h in pre_registered_hypotheses)
        + "\n\nDraft the capability-gap analysis now, following the skill's Step 5 structure."
    )


def illustrator_classify_and_prompt_task(
    section: dict[str, Any] | None,
    paper_cards: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    is_survey_level: bool = False,
    outline: dict[str, Any] | None = None,
) -> str:
    if is_survey_level:
        return (
            f"Illustrate the SURVEY'S OWN STRUCTURE (Figure 1 / graphical abstract), "
            f"not one section.\n\noutline.json:\n{json.dumps(outline, ensure_ascii=False, indent=2)}\n\n"
            "Classify the content shape (default: G), select a structure, and assemble the prompt."
        )
    return (
        f"Section: {section['id']} — {section['title']}\n"
        f"Key questions: {section['key_questions']}\n\n"
        f"Paper cards for this section:\n{json.dumps(paper_cards, ensure_ascii=False, indent=2)}\n\n"
        f"Claim ledger entries for this section:\n{json.dumps(claims, ensure_ascii=False, indent=2)}\n\n"
        "Classify the content shape, select a diagram structure, and assemble the prompt now."
    )
