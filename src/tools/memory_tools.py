"""save_paper_card — the tool Researcher calls to persist a Tier B deep-dive result.
See 设计框架.md §4.1, §5.2 (schema), §18.1 (Tier A/B split), and
src/prompts/researcher_system.md (the exact JSON shape the model is asked to produce).

This is deliberately a structured tool rather than a free-text file write: it validates
required fields before ever touching disk, so a malformed model output fails loudly as
a tool-error envelope (§4.2) instead of silently corrupting paper_cards/*.md.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.core.tool_registry import error_envelope
from src.memory.paper_card import PaperCard, write_paper_card
from src.sandbox.fs_guard import PathEscapeError, resolve_workspace_path

_REQUIRED_FIELDS = ("bibkey", "title", "evidence_level")


async def save_paper_card(card_data: dict[str, Any], run_dir: Path) -> dict[str, Any]:
    """card_data matches researcher_system.md's output schema (bibkey, evidence_level,
    core_problem, method, key_conclusions, relation_to_survey, verbatim_quotes) plus
    the metadata fields (doc_id, unique_id, title, authors, year, venue, source)
    already known from Corpus Builder's selection. Returns the §4.2 error envelope on
    a missing required field or a filesystem-guard rejection — never raises."""
    missing = [f for f in _REQUIRED_FIELDS if not card_data.get(f)]
    if missing:
        return error_envelope(
            "invalid_args", f"save_paper_card missing required field(s): {missing}", retriable=False
        )
    run_dir = Path(run_dir)
    try:
        resolve_workspace_path(run_dir, f"paper_cards/{card_data['bibkey']}.md")
        card = _paper_card_from_dict(card_data)
        path = write_paper_card(card, run_dir)
    except PathEscapeError as e:
        return error_envelope("permission_denied", str(e), retriable=False)
    except Exception as e:  # noqa: BLE001 - tool boundary must not raise into Agent Loop
        return error_envelope("unknown", f"save_paper_card failed: {e!r}", retriable=True)
    return {"ok": True, "bibkey": card.bibkey, "path": str(path), "evidence_level": card.evidence_level}


def _paper_card_from_dict(card_data: dict[str, Any]) -> PaperCard:
    """Pure mapping helper, split out so it's unit-testable without touching disk."""
    return PaperCard(
        bibkey=card_data["bibkey"],
        doc_id=card_data.get("doc_id"),
        unique_id=card_data.get("unique_id"),
        title=card_data["title"],
        authors=card_data.get("authors", []),
        year=card_data.get("year"),
        venue=card_data.get("venue"),
        source=card_data.get("source", "sciverse_fulltext"),
        evidence_level=card_data["evidence_level"],
        score=card_data.get("score"),
        subtopic=card_data.get("subtopic"),
        relevance_sections=card_data.get("relevance_sections", []),
        confidence=card_data.get("confidence", "medium"),
        degradation_reason=card_data.get("degradation_reason"),
        design=card_data.get("design"),
        key_findings=card_data.get("key_findings", []),
        limitations=card_data.get("limitations"),
        core_problem=card_data.get("core_problem"),
        method=card_data.get("method"),
        key_conclusions=card_data.get("key_conclusions", []),
        relation_to_survey=card_data.get("relation_to_survey"),
        verbatim_quotes=card_data.get("verbatim_quotes", []),
    )
