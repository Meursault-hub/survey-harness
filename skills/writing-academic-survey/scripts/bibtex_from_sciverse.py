"""Deterministic Sciverse/OpenAlex metadata -> BibTeX entry converter, invoked by the
`generate_bibtex` tool (src/tools/bibtex_tools.py). Kept alongside the skill so the
Editor's SKILL.md can point at it without loading its body into context (L3 of
progressive disclosure, 设计框架.md §6.1) — the model calls this via the tool, it never
reads this file directly.
"""
from __future__ import annotations

from typing import Any


def paper_metadata_to_bibtex(metadata: dict[str, Any], bibkey: str) -> str:
    """metadata keys expected: title, authors (list[str]), year, venue, doi (optional).
    Missing author/year/venue/doi get a placeholder value AND a warning is surfaced to
    the caller (see 资料.md's BibTeX-cleaning notes) — never silently omit a required
    BibTeX field."""
    raise NotImplementedError
