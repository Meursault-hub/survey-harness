"""paper_cards/{bibkey}.md read/write. See 设计框架.md §5.2 for the schema, §18.1 for the
Tier A (abstract_only) vs Tier B (fulltext) field split.

File shape: a YAML frontmatter block (the fields Corpus Builder's Tier A scoring pass
already knows) followed by a Markdown body rendered in a strict, line-oriented layout
(not free prose) so read_paper_card can invert write_paper_card exactly — this file is
both the human-readable artifact 代码构建计划.md Phase 2 asks a person to eyeball, and a
machine round-trip target.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml


@dataclass
class PaperCard:
    bibkey: str
    doc_id: str | None
    unique_id: str | None
    title: str
    authors: list[str]
    year: int | None
    venue: str | None
    source: Literal["sciverse_fulltext", "sciverse_abstract_only", "mineru_parsed"]
    evidence_level: Literal["abstract_only", "fulltext"]
    score: float | None = None            # Tier A batch score, 1-10
    subtopic: str | None = None           # only assigned when score >= 5, §18.2
    relevance_sections: list[str] = field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"
    degradation_reason: str | None = None
    design: str | None = None             # Tier A extraction
    key_findings: list[str] = field(default_factory=list)
    limitations: str | None = None
    # Tier B only (evidence_level == "fulltext"), produced by Researcher via the
    # save_paper_card tool (src/tools/memory_tools.py) — see 设计框架.md §5.2.
    core_problem: str | None = None
    method: str | None = None
    key_conclusions: list[dict] = field(default_factory=list)   # [{text, locator}]
    relation_to_survey: str | None = None
    verbatim_quotes: list[dict] = field(default_factory=list)   # [{text, locator}]


_FRONTMATTER_FIELDS = (
    "bibkey", "doc_id", "unique_id", "title", "authors", "year", "venue", "source",
    "evidence_level", "score", "subtopic", "relevance_sections", "confidence",
    "degradation_reason",
)
_NONE_REPORTED = "(none reported)"


def _clean_optional(value: str | None) -> str:
    return value if value else _NONE_REPORTED


def _render_locator_item(item: dict[str, Any], *, quoted: bool) -> str:
    text = f'"{item["text"]}"' if quoted else item["text"]
    locator = item.get("locator")
    suffix = f" [locator: {locator}]" if locator else " [no locator]"
    return f"  - {text}{suffix}"


def _render_tier_a(card: PaperCard) -> str:
    lines = ["## Tier A structured extraction", "", f"- Design: {_clean_optional(card.design)}", "- Key findings:"]
    lines.extend([f"  - {finding}" for finding in card.key_findings] or [f"  - {_NONE_REPORTED}"])
    lines.append(f"- Limitations: {_clean_optional(card.limitations)}")
    return "\n".join(lines)


def _render_tier_b(card: PaperCard) -> str:
    lines = [
        "## Tier B deep dive", "",
        f"- Core problem: {_clean_optional(card.core_problem)}",
        f"- Method: {_clean_optional(card.method)}",
        "- Key conclusions:",
    ]
    lines.extend([_render_locator_item(c, quoted=False) for c in card.key_conclusions] or [f"  - {_NONE_REPORTED}"])
    lines.append(f"- Relation to survey: {_clean_optional(card.relation_to_survey)}")
    lines.append("- Verbatim quotes:")
    lines.extend([_render_locator_item(q, quoted=True) for q in card.verbatim_quotes] or [f"  - {_NONE_REPORTED}"])
    return "\n".join(lines)


def write_paper_card(card: PaperCard, run_dir: Path) -> Path:
    frontmatter_dict = {name: getattr(card, name) for name in _FRONTMATTER_FIELDS}
    frontmatter = yaml.safe_dump(frontmatter_dict, allow_unicode=True, sort_keys=False)

    body_parts = [_render_tier_a(card)]
    if card.evidence_level == "fulltext":
        body_parts.append(_render_tier_b(card))

    text = f"---\n{frontmatter}---\n\n" + "\n\n".join(body_parts) + "\n"

    path = run_dir / "paper_cards" / f"{card.bibkey}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        raise ValueError("paper card is missing its YAML frontmatter block")
    closing = text.find("\n---", 3)
    if closing == -1:
        raise ValueError("paper card frontmatter is never closed with a second '---'")
    frontmatter = yaml.safe_load(text[3:closing]) or {}
    body_start = text.find("\n", closing + 4)
    body = text[body_start + 1 :] if body_start != -1 else ""
    return frontmatter, body


def _extract_section(body: str, header: str) -> str | None:
    match = re.search(re.escape(header) + r"\n(.*?)(?=\n## |\Z)", body, re.DOTALL)
    return match.group(1).strip("\n") if match else None


def _extract_field(section: str, label: str) -> str | None:
    match = re.search(rf"^- {re.escape(label)}: (.*)$", section, re.MULTILINE)
    if not match:
        return None
    value = match.group(1).strip()
    return None if value == _NONE_REPORTED else value


def _extract_bullet_list(section: str, label: str) -> list[str]:
    match = re.search(rf"^- {re.escape(label)}:\n((?:  - .*\n?)*)", section, re.MULTILINE)
    if not match:
        return []
    items = [line[4:].strip() for line in match.group(1).splitlines() if line.strip()]
    return [] if items == [_NONE_REPORTED] else items

_LOCATOR_SUFFIX_RE = re.compile(r"^(.*?)\s*\[(?:locator: (?P<locator>.*)|no locator)\]$")


def _extract_locator_list(section: str, label: str, *, quoted: bool) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for raw in _extract_bullet_list(section, label):
        match = _LOCATOR_SUFFIX_RE.match(raw)
        text, locator = (match.group(1).strip(), match.group("locator")) if match else (raw, None)
        if quoted and text.startswith('"') and text.endswith('"'):
            text = text[1:-1]
        items.append({"text": text, "locator": locator})
    return items


def read_paper_card(bibkey: str, run_dir: Path) -> PaperCard:
    path = run_dir / "paper_cards" / f"{bibkey}.md"
    frontmatter, body = _split_frontmatter(path.read_text(encoding="utf-8"))

    tier_a = _extract_section(body, "## Tier A structured extraction") or ""
    tier_b = _extract_section(body, "## Tier B deep dive")

    return PaperCard(
        bibkey=frontmatter["bibkey"],
        doc_id=frontmatter.get("doc_id"),
        unique_id=frontmatter.get("unique_id"),
        title=frontmatter["title"],
        authors=frontmatter.get("authors", []),
        year=frontmatter.get("year"),
        venue=frontmatter.get("venue"),
        source=frontmatter["source"],
        evidence_level=frontmatter["evidence_level"],
        score=frontmatter.get("score"),
        subtopic=frontmatter.get("subtopic"),
        relevance_sections=frontmatter.get("relevance_sections", []),
        confidence=frontmatter.get("confidence", "medium"),
        degradation_reason=frontmatter.get("degradation_reason"),
        design=_extract_field(tier_a, "Design"),
        key_findings=_extract_bullet_list(tier_a, "Key findings"),
        limitations=_extract_field(tier_a, "Limitations"),
        core_problem=_extract_field(tier_b, "Core problem") if tier_b else None,
        method=_extract_field(tier_b, "Method") if tier_b else None,
        key_conclusions=_extract_locator_list(tier_b, "Key conclusions", quoted=False) if tier_b else [],
        relation_to_survey=_extract_field(tier_b, "Relation to survey") if tier_b else None,
        verbatim_quotes=_extract_locator_list(tier_b, "Verbatim quotes", quoted=True) if tier_b else [],
    )


def load_papers_index(run_dir: Path) -> dict[str, list[str]]:
    """papers_index.json: section_id/tag -> [bibkey, ...] inverted index for
    just-in-time retrieval (设计框架.md §5.3) — no vector DB needed at this scale."""
    index: dict[str, list[str]] = {}
    cards_dir = run_dir / "paper_cards"
    if not cards_dir.exists():
        return index
    for path in sorted(cards_dir.glob("*.md")):
        card = read_paper_card(path.stem, run_dir)
        for section_id in card.relevance_sections:
            index.setdefault(section_id, []).append(card.bibkey)
        if card.subtopic:
            index.setdefault(card.subtopic, []).append(card.bibkey)
    return index
