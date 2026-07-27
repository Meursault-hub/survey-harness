"""Stage 2b: Researcher — emergency full-corpus PaperCard generation.

The original plan used an Agent Loop per Tier B paper. The emergency route avoids that
extra model-call fanout: selected papers become abstract-level cards immediately, while
Tier B papers opportunistically call Sciverse full text and add honest offset locators
when available. This keeps Phase 6 fast, resumable, and good enough for full-paper
drafting.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from src.memory.paper_card import PaperCard, read_paper_card, write_paper_card
from src.tools.sciverse_tools import read_paper_fulltext


def _clean_text(value: Any, max_chars: int | None = None) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars].rstrip() if max_chars is not None else text


def _clean_authors(authors: Any) -> list[str]:
    if not isinstance(authors, list):
        return []
    clean: list[str] = []
    for author in authors:
        text = _clean_text(author)
        # Sciverse sometimes returns protobuf byte-array dumps such as
        # "[[116 105 109 ...]]"; keeping that noise hurts later prompts more than an
        # empty author list does.
        if text.startswith("[[") and re.fullmatch(r"[\[\]\d\s,\\\"uA-Fa-f.-]+", text[:500]):
            continue
        if text and len(text) < 120:
            clean.append(text)
    return clean[:12]


def _section_lookup(outline: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {section["id"]: section for section in outline.get("sections", [])}


def _relation_to_survey(paper: dict[str, Any], outline: dict[str, Any]) -> str:
    sections = _section_lookup(outline)
    titles = [
        sections[section_id]["title"]
        for section_id in paper.get("selected_section_ids") or paper.get("source_section_ids") or []
        if section_id in sections
    ]
    if not titles:
        return "Supports the survey's discussion of world model foundations and applications."
    return "Supports: " + "; ".join(titles) + "."


def _phrases_for_locator(text: str) -> list[str]:
    text = re.sub(r"[^A-Za-z0-9 ]+", " ", text)
    words = [w for w in text.split() if len(w) > 3]
    phrases: list[str] = []
    for size in (8, 6, 4):
        for start in range(0, max(0, len(words) - size + 1)):
            phrase = " ".join(words[start : start + size])
            if len(phrase) >= 24:
                phrases.append(phrase)
        if phrases:
            break
    return phrases[:8]


def _find_locator(claim: str, full_text: str) -> str | None:
    lowered = full_text.lower()
    for phrase in _phrases_for_locator(claim):
        idx = lowered.find(phrase.lower())
        if idx != -1:
            end = min(len(full_text), idx + max(180, len(phrase)))
            return f"sciverse content offset {idx}-{end}"
    return None


def _abstract_card(paper: dict[str, Any], outline: dict[str, Any], degradation_reason: str | None = None) -> PaperCard:
    extraction = paper.get("extraction") if isinstance(paper.get("extraction"), dict) else {}
    return PaperCard(
        bibkey=paper["bibkey"],
        doc_id=paper.get("doc_id"),
        unique_id=paper.get("unique_id"),
        title=_clean_text(paper.get("title")),
        authors=_clean_authors(paper.get("authors")),
        year=paper.get("year"),
        venue=paper.get("venue"),
        source="sciverse_abstract_only",
        evidence_level="abstract_only",
        score=paper.get("score"),
        subtopic=paper.get("subtopic"),
        relevance_sections=paper.get("selected_section_ids") or paper.get("source_section_ids") or [],
        confidence="medium" if not degradation_reason else "low",
        degradation_reason=degradation_reason,
        design=_clean_text(extraction.get("design") or paper.get("abstract"), 600),
        key_findings=[_clean_text(x, 300) for x in (extraction.get("key_findings") or []) if _clean_text(x)],
        limitations=_clean_text(extraction.get("limitations"), 500),
        relation_to_survey=_relation_to_survey(paper, outline),
    )


def _fulltext_card(paper: dict[str, Any], outline: dict[str, Any], full_text: str) -> PaperCard:
    base = _abstract_card(paper, outline)
    findings = base.key_findings or [_clean_text(paper.get("abstract"), 220)]
    key_conclusions = [
        {"text": finding, "locator": _find_locator(finding, full_text)}
        for finding in findings[:4]
    ]
    abstract = _clean_text(paper.get("abstract"), 900)
    method = base.design or abstract
    title_locator = _find_locator(paper.get("title", ""), full_text)
    quotes = []
    if abstract:
        locator = _find_locator(abstract, full_text)
        if locator:
            quotes.append({"text": abstract[:300], "locator": locator})
    if not quotes and title_locator:
        quotes.append({"text": _clean_text(paper.get("title"), 180), "locator": title_locator})
    return PaperCard(
        bibkey=base.bibkey,
        doc_id=base.doc_id,
        unique_id=base.unique_id,
        title=base.title,
        authors=base.authors,
        year=base.year,
        venue=base.venue,
        source="sciverse_fulltext",
        evidence_level="fulltext",
        score=base.score,
        subtopic=base.subtopic,
        relevance_sections=base.relevance_sections,
        confidence="high" if any(c.get("locator") for c in key_conclusions) else "medium",
        design=base.design,
        key_findings=base.key_findings,
        limitations=base.limitations,
        core_problem=abstract[:500] if abstract else base.design,
        method=method[:700] if method else None,
        key_conclusions=key_conclusions,
        relation_to_survey=base.relation_to_survey,
        verbatim_quotes=quotes,
    )


def card_is_valid(run_dir: Path, bibkey: str) -> bool:
    try:
        read_paper_card(bibkey, run_dir)
        return True
    except Exception:
        return False


async def build_paper_card(
    paper: dict[str, Any],
    outline: dict[str, Any],
    run_dir: Path,
    tier_b_doc_ids: set[str],
    *,
    enable_fulltext: bool = True,
    max_fulltext_chars: int = 16000,
) -> dict[str, Any]:
    """Builds and writes one PaperCard. Returns a JSONL-friendly status row."""
    bibkey = paper["bibkey"]
    is_tier_b = paper.get("doc_id") in tier_b_doc_ids or paper.get("tier_b_promoted") is True
    if card_is_valid(run_dir, bibkey):
        card = read_paper_card(bibkey, run_dir)
        should_upgrade = (
            enable_fulltext
            and is_tier_b
            and card.evidence_level == "abstract_only"
            and card.degradation_reason == "fulltext disabled for this Phase 6 run"
        )
        if not should_upgrade:
            return {
                "bibkey": bibkey,
                "doc_id": paper.get("doc_id"),
                "status": "skipped_existing",
                "evidence_level": card.evidence_level,
                "path": str(run_dir / "paper_cards" / f"{bibkey}.md"),
            }

    card: PaperCard
    fulltext_status = "not_attempted"
    degradation_reason = None

    if enable_fulltext and is_tier_b and paper.get("doc_id"):
        result = await read_paper_fulltext(str(paper["doc_id"]), max_chars=max_fulltext_chars)
        fulltext_status = result.get("status") or ("error" if result.get("ok") is False else "unknown")
        if result.get("status") == "OK" and _clean_text(result.get("text")):
            card = _fulltext_card(paper, outline, result["text"])
        else:
            degradation_reason = result.get("message") or result.get("status") or "full text unavailable"
            card = _abstract_card(paper, outline, degradation_reason=degradation_reason)
    else:
        if is_tier_b and not enable_fulltext:
            degradation_reason = "fulltext disabled for this Phase 6 run"
        card = _abstract_card(paper, outline, degradation_reason=degradation_reason)

    path = write_paper_card(card, run_dir)
    return {
        "bibkey": bibkey,
        "doc_id": paper.get("doc_id"),
        "title": paper.get("title"),
        "status": "written",
        "tier_b_promoted": is_tier_b,
        "fulltext_status": fulltext_status,
        "evidence_level": card.evidence_level,
        "degradation_reason": card.degradation_reason,
        "relevance_sections": card.relevance_sections,
        "path": str(path),
    }


async def build_paper_cards_batch(
    selected_papers: list[dict[str, Any]],
    tier_b_papers: list[dict[str, Any]],
    outline: dict[str, Any],
    run_dir: Path,
    *,
    max_papers: int | None = None,
    enable_fulltext: bool = True,
    sleep_seconds: float = 0,
) -> list[dict[str, Any]]:
    tier_b_doc_ids = {paper["doc_id"] for paper in tier_b_papers if paper.get("doc_id")}
    statuses: list[dict[str, Any]] = []
    papers = selected_papers[:max_papers] if max_papers else selected_papers
    for idx, paper in enumerate(papers, start=1):
        status = await build_paper_card(
            paper,
            outline,
            run_dir,
            tier_b_doc_ids,
            enable_fulltext=enable_fulltext,
        )
        status["index"] = idx
        status["total"] = len(papers)
        statuses.append(status)
        print(
            f"[Phase 6] {idx}/{len(papers)} {status['bibkey']} -> "
            f"{status['status']}, evidence={status['evidence_level']}, fulltext={status.get('fulltext_status')}"
        )
        if sleep_seconds > 0 and idx < len(papers):
            await asyncio.sleep(sleep_seconds)
    return statuses


def write_papers_index(run_dir: Path) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    cards_dir = run_dir / "paper_cards"
    for path in sorted(cards_dir.glob("*.md")) if cards_dir.exists() else []:
        card = read_paper_card(path.stem, run_dir)
        for section_id in card.relevance_sections:
            index.setdefault(section_id, []).append(card.bibkey)
        if card.subtopic:
            index.setdefault(card.subtopic, []).append(card.bibkey)
    (run_dir / "papers_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index


async def deep_dive_paper(paper: dict[str, Any], section_id: str) -> dict[str, Any]:
    """Compatibility wrapper for the original Phase 6 signature.

    The emergency pipeline uses build_paper_card() instead because writing requires a
    run_dir and the full outline. This wrapper returns the paper metadata plus the
    requested section id for callers that still import the old symbol.
    """
    return {"paper": paper, "section_id": section_id, "status": "use_build_paper_card_in_emergency_route"}


async def run_researcher_for_section(section: dict[str, Any], tier_b_papers: list[dict[str, Any]]) -> None:
    """Compatibility no-op for the original section-concurrent design."""
    return None
