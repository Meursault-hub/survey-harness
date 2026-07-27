"""Builds a ToolRegistry pre-loaded with ToolSpecs for the currently-implemented tools,
each wired to its config/tool_permissions.yaml timeout/retry settings. This module
grows incrementally alongside the agents that need each tool (see 代码构建计划.md's
per-phase tool list) — only tools with a real src/tools/*.py implementation get a
builder here; do not pre-register stubs.
"""
from __future__ import annotations

from typing import Callable

from config.settings import load_tool_permissions
from src.core.tool_registry import ToolRegistry, ToolSpec
from src.tools.sciverse_tools import get_citation_network, read_paper_fulltext, search_literature


def _timeout_and_retries(tool_name: str) -> tuple[float, int]:
    entry = load_tool_permissions().get("tools", {}).get(tool_name, {})
    return float(entry.get("timeout_seconds", 15)), int(entry.get("retries", 0))


def _search_literature_spec() -> ToolSpec:
    timeout, retries = _timeout_and_retries("search_literature")
    return ToolSpec(
        name="search_literature",
        description=(
            "Search scientific literature via Sciverse. WHAT: returns candidate papers or "
            "evidence chunks for a research query. WHEN: use mode='semantic' for broad "
            "recall on a research question (returns scored text chunks, good for "
            "discovering perspectives/prior surveys); use mode='structured' for precise "
            "filtering by year/venue/citation count (returns paper-level metadata, good for "
            "finding high-citation prior surveys). LIMITS: top_k <= 50; never mix the two "
            "modes' filter syntax."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "natural-language research question or keyword query"},
                "mode": {
                    "type": "string",
                    "enum": ["semantic", "structured"],
                    "description": "'semantic' for broad recall (default choice); 'structured' for precise year/venue/citation filtering",
                },
                "filters": {
                    "description": (
                        "semantic mode: nested object, e.g. {\"publication_published_year\": "
                        "{\"gte\": 2020, \"lte\": 2026}, \"citation_count\": {\"gte\": 50}}. "
                        "structured mode: array of {\"field\", \"operator\", \"value\"} objects "
                        "using FILTER_OP_* operator names, e.g. [{\"field\": "
                        "\"publication_published_year\", \"operator\": \"FILTER_OP_GTE\", \"value\": 2022}]."
                    )
                },
                "top_k": {"type": "integer", "description": "number of results to return, 1-50"},
            },
            "required": ["query", "mode"],
        },
        handler=search_literature,
        timeout_seconds=timeout,
        max_retries=retries,
    )


def _get_citation_network_spec() -> ToolSpec:
    timeout, retries = _timeout_and_retries("get_citation_network")
    return ToolSpec(
        name="get_citation_network",
        description=(
            "Look up a paper's citation graph via Sciverse. WHAT: returns papers that cite "
            "it, papers it references, or related works. WHEN: use after a structured "
            "search_literature call has given you a paper's unique_id, to snowball-expand "
            "coverage of a subtopic. LIMITS: requires unique_id, NOT doc_id — these are "
            "different identifiers, do not substitute one for the other."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "unique_id": {
                    "type": "string",
                    "description": "the paper's unique_id from a prior structured search_literature result — NOT doc_id",
                },
                "relation": {
                    "type": "string",
                    "enum": ["CITATIONS", "REFERENCES", "RELATED_WORKS"],
                    "description": "CITATIONS = who cites this paper; REFERENCES = what this paper cites; RELATED_WORKS = related items",
                },
                "page": {"type": "integer", "description": "1-indexed page number"},
                "page_size": {"type": "integer", "description": "results per page"},
            },
            "required": ["unique_id"],
        },
        handler=get_citation_network,
        timeout_seconds=timeout,
        max_retries=retries,
    )


def _read_paper_fulltext_spec() -> ToolSpec:
    timeout, retries = _timeout_and_retries("read_paper_fulltext")
    return ToolSpec(
        name="read_paper_fulltext",
        description=(
            "Read paper full text from Sciverse /content. WHAT: returns concatenated text "
            "plus status='OK', or status='NO_FULLTEXT_AVAILABLE' on expected 404. WHEN: "
            "use only for Tier B deep-dive papers after Corpus Builder selection. LIMITS: "
            "doc_id must be the full 64-character hash; if unavailable, degrade to the "
            "abstract-level PaperCard rather than blocking the pipeline."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "doc_id": {"type": "string", "description": "64-character Sciverse doc_id hash"},
                "max_chars": {"type": "integer", "description": "maximum full-text characters to return"},
            },
            "required": ["doc_id"],
        },
        handler=read_paper_fulltext,
        timeout_seconds=timeout,
        max_retries=retries,
    )


_BUILDERS: dict[str, Callable[[], ToolSpec]] = {
    "search_literature": _search_literature_spec,
    "get_citation_network": _get_citation_network_spec,
    "read_paper_fulltext": _read_paper_fulltext_spec,
}


def build_tool_registry(names: list[str]) -> ToolRegistry:
    registry = ToolRegistry()
    for name in names:
        builder = _BUILDERS.get(name)
        if builder is None:
            raise KeyError(f"no ToolSpec builder registered for {name!r} yet — see src/tools/registry_factory.py")
        registry.register(builder())
    return registry
