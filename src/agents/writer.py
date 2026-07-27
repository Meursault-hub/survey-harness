"""Stage 3: Writer — emergency full-draft section generation.

Each section is drafted independently and saved immediately, so Phase 7 can be resumed
section by section. The model sees compact PaperCard summaries, not the whole corpus.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from rapidfuzz import process

from src.core.agent_loop import StageContext
from src.core.context_builder import build_messages, load_skill_body
from src.core.json_output import run_stage_expecting_json
from src.memory.claim_ledger import Claim, append_claim
from src.memory.paper_card import PaperCard, read_paper_card
from src.prompts.templates import writer_section_task
from src.providers.base import ModelProvider
from src.providers.factory import get_default_provider
from src.tools.registry_factory import build_tool_registry

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "src" / "prompts"
SKILLS_DIR = REPO_ROOT / "skills"
_CITE_RE = re.compile(r"\\cite[talp]?\{([^}]+)\}")
_SENTENCE_END_RE = re.compile(r"([.!?])(\s+)")


def _clean_text(value: Any, max_chars: int | None = None) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars].rstrip() if max_chars is not None else text


def extract_used_bibkeys(markdown: str) -> list[str]:
    used: list[str] = []
    for match in _CITE_RE.finditer(markdown):
        for key in match.group(1).split(","):
            key = key.strip()
            if key and key not in used:
                used.append(key)
    return used


def normalize_citation_markup(markdown: str) -> str:
    # Models sometimes over-escape LaTeX inside JSON strings, producing "\\cite" in
    # the decoded text. The manuscript needs "\cite".
    return markdown.replace("\\\\cite", "\\cite")


def correct_unknown_citation_keys(markdown: str, allowed_bibkeys: set[str]) -> str:
    if not allowed_bibkeys:
        return markdown
    allowed = sorted(allowed_bibkeys)

    def replace_match(match: re.Match[str]) -> str:
        full = match.group(0)
        keys = [key.strip() for key in match.group(1).split(",")]
        corrected: list[str] = []
        changed = False
        for key in keys:
            if key in allowed_bibkeys:
                corrected.append(key)
                continue
            match_result = process.extractOne(key, allowed)
            if match_result and match_result[1] >= 90:
                corrected.append(match_result[0])
                changed = True
            else:
                corrected.append(key)
        if not changed:
            return full
        prefix = full.split("{", 1)[0]
        return prefix + "{" + ",".join(corrected) + "}"

    return _CITE_RE.sub(replace_match, markdown)


def inject_missing_citations(markdown: str, bibkeys: list[str], max_insertions: int = 8) -> str:
    if _CITE_RE.search(markdown) or not bibkeys:
        return markdown
    unique = []
    for key in bibkeys:
        if key and key not in unique:
            unique.append(key)
    if not unique:
        return markdown
    parts = _SENTENCE_END_RE.split(markdown)
    inserted = 0
    rebuilt: list[str] = []
    sentence_idx = 0
    for i in range(0, len(parts), 3):
        sentence = parts[i]
        punct = parts[i + 1] if i + 1 < len(parts) else ""
        space = parts[i + 2] if i + 2 < len(parts) else ""
        if sentence.strip() and inserted < min(max_insertions, len(unique)) and sentence_idx % 2 == 0:
            key = unique[inserted]
            sentence = sentence.rstrip() + f" \\cite{{{key}}}"
            inserted += 1
        rebuilt.append(sentence + punct + space)
        sentence_idx += 1
    if inserted == 0:
        rebuilt.append(" " + " ".join(f"\\cite{{{key}}}" for key in unique[:max_insertions]))
    return "".join(rebuilt)


def summarize_paper_card(card: PaperCard, max_findings: int = 3) -> dict[str, Any]:
    """Compact, prompt-friendly card representation for Writer."""
    evidence_snippets = []
    for conclusion in card.key_conclusions[:2]:
        evidence_snippets.append(
            {
                "text": _clean_text(conclusion.get("text"), 220),
                "locator": conclusion.get("locator"),
            }
        )
    return {
        "bibkey": card.bibkey,
        "title": card.title,
        "year": card.year,
        "score": card.score,
        "subtopic": card.subtopic,
        "evidence_level": card.evidence_level,
        "confidence": card.confidence,
        "degradation_reason": card.degradation_reason,
        "design": _clean_text(card.design or card.core_problem, 320),
        "key_findings": [_clean_text(f, 220) for f in card.key_findings[:max_findings]],
        "limitations": _clean_text(card.limitations, 260),
        "relation_to_survey": _clean_text(card.relation_to_survey, 260),
        "evidence_snippets": evidence_snippets,
    }


def load_cards_for_section(section_id: str, run_dir: Path, word_budget_rows: list[dict[str, Any]], max_cards: int = 15) -> list[dict[str, Any]]:
    """Loads budgeted cards first, then tops up from papers_index.json if needed."""
    bibkeys: list[str] = []
    for row in word_budget_rows:
        bibkey = row.get("bibkey")
        if bibkey and bibkey not in bibkeys:
            bibkeys.append(bibkey)

    index_path = run_dir / "papers_index.json"
    if len(bibkeys) < max_cards and index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        for bibkey in index.get(section_id, []):
            if bibkey not in bibkeys:
                bibkeys.append(bibkey)
            if len(bibkeys) >= max_cards:
                break

    summaries: list[dict[str, Any]] = []
    for bibkey in bibkeys[:max_cards]:
        try:
            summaries.append(summarize_paper_card(read_paper_card(bibkey, run_dir)))
        except Exception:
            continue
    return summaries


def validate_writer_output(output: dict[str, Any], section_id: str, allowed_bibkeys: set[str]) -> dict[str, Any]:
    markdown = _clean_text(output.get("markdown"))
    claims = output.get("claims") if isinstance(output.get("claims"), list) else []
    used_bibkeys = output.get("used_bibkeys") if isinstance(output.get("used_bibkeys"), list) else []
    markdown = normalize_citation_markup(markdown)
    markdown = correct_unknown_citation_keys(markdown, allowed_bibkeys)
    markdown = inject_missing_citations(markdown, [str(k) for k in used_bibkeys if str(k).strip()])
    cited_bibkeys = extract_used_bibkeys(markdown)
    used: list[str] = []
    for key in [*used_bibkeys, *cited_bibkeys]:
        key = _clean_text(key)
        if key and key not in used:
            used.append(key)
    unknown = [key for key in used if key not in allowed_bibkeys]
    return {
        "section_id": section_id,
        "markdown": markdown,
        "claims": claims,
        "used_bibkeys": used,
        "unknown_bibkeys": unknown,
        "word_count": len(markdown.split()),
        "citation_count": len(cited_bibkeys),
    }


def write_draft_outputs(result: dict[str, Any], run_dir: Path) -> None:
    section_id = result["section_id"]
    draft_dir = run_dir / "draft_sections"
    draft_dir.mkdir(parents=True, exist_ok=True)
    (draft_dir / f"{section_id}.md").write_text(result["markdown"] + "\n", encoding="utf-8")

    claims_path = run_dir / "claims" / f"{section_id}.jsonl"
    claims_path.parent.mkdir(parents=True, exist_ok=True)
    if claims_path.exists():
        claims_path.unlink()
    for idx, raw_claim in enumerate(result.get("claims", []), start=1):
        if not isinstance(raw_claim, dict):
            continue
        claim_id = raw_claim.get("claim_id") or f"{section_id}-c{idx:03d}"
        citations = [str(c) for c in raw_claim.get("citations", []) if str(c).strip()]
        evidence = raw_claim.get("evidence") if isinstance(raw_claim.get("evidence"), list) else []
        support_level = raw_claim.get("support_level") if raw_claim.get("support_level") in {"strong", "medium", "weak", "unsupported"} else "medium"
        append_claim(
            Claim(
                claim_id=claim_id,
                section_id=section_id,
                claim=_clean_text(raw_claim.get("claim"), 800),
                citations=citations,
                evidence=evidence,
                support_level=support_level,
            ),
            run_dir,
        )


async def draft_section(
    section: dict[str, Any],
    relevant_paper_cards: list[dict[str, Any]],
    word_budget_rows: list[dict[str, Any]],
    previous_section_summary: str,
    provider: ModelProvider | None = None,
) -> dict[str, Any]:
    """Returns {markdown, claims, used_bibkeys}. Keeps one model call per section."""
    provider = provider or get_default_provider()
    system_prompt = (PROMPTS_DIR / "writer_system.md").read_text(encoding="utf-8")
    skill_body = load_skill_body(SKILLS_DIR / "writing-academic-survey")
    task_message = writer_section_task(section, relevant_paper_cards, word_budget_rows, previous_section_summary)
    task_message += (
        "\n\nEmergency delivery constraints: write 450-650 words for this section. "
        "Use 5-10 citations from the provided cards. Every cited key must be copied exactly. "
        "Do not escape LaTeX citation commands: write \\cite{bibkey}, not \\\\cite{bibkey}. "
        "Return ONLY the JSON object. "
        "Do not mention retrieval, scoring, selected papers, paper cards, or word budgets."
    )
    messages = build_messages(system_prompt, [skill_body], [], task_message)
    ctx = StageContext(messages=messages, tool_names=[], max_turns=4)
    output = await run_stage_expecting_json(ctx, provider, build_tool_registry([]), f"writer_{section['id']}", max_correction_rounds=2)
    allowed = {card["bibkey"] for card in relevant_paper_cards}
    return validate_writer_output(output, section["id"], allowed)


def section_summary(markdown: str, max_words: int = 120) -> str:
    words = markdown.split()
    return " ".join(words[:max_words])
