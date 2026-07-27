"""Fallback evidence sources when Sciverse coverage is insufficient: arXiv, Crossref,
OpenAlex. See 设计框架.md §4.1 (web_search_fallback) and §15 (risk: Sciverse is a new
platform, full-text coverage unverified at scale).

Phase 3 (代码构建计划.md) implements only source="openalex" — it needs no API key and
covers the common case. arxiv/crossref are deferred to Phase 15, which is when the
build plan schedules broadening fallback coverage for the final scale-up pass.
"""
from __future__ import annotations

from typing import Any

from src.core.tool_registry import error_envelope
from src.tools.http_client import guarded_request

OPENALEX_BASE_URL = "https://api.openalex.org"


def _reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str | None:
    """OpenAlex never returns a plain abstract string — only an inverted index
    (word -> [positions]), presumably for copyright reasons. Reassemble it into text."""
    if not inverted_index:
        return None
    positions: dict[int, str] = {}
    for word, idxs in inverted_index.items():
        for i in idxs:
            positions[i] = word
    return " ".join(positions[i] for i in sorted(positions))


async def web_search_fallback(query: str, source: str = "openalex", top_k: int = 20) -> dict[str, Any]:
    """source in {arxiv, crossref, openalex}. Same truncation/error-envelope conventions
    as sciverse_tools.search_literature."""
    if source != "openalex":
        return error_envelope(
            "invalid_args",
            f"source={source!r} is not implemented yet (Phase 15 adds arxiv/crossref); use source='openalex'",
            retriable=False,
        )

    response = await guarded_request(
        "GET", f"{OPENALEX_BASE_URL}/works", params={"search": query, "per_page": min(top_k, 200)}, timeout=15
    )
    if response.status_code != 200:
        error_type = "rate_limited" if response.status_code == 429 else "network"
        return error_envelope(
            error_type, f"OpenAlex /works failed: HTTP {response.status_code}: {response.text[:500]}",
            retriable=response.status_code == 429 or response.status_code >= 500,
        )

    body = response.json()
    results = []
    for item in body.get("results", []):
        primary_location = item.get("primary_location") or {}
        venue = (primary_location.get("source") or {}).get("display_name")
        results.append(
            {
                "title": item.get("title"),
                "doi": item.get("doi"),
                "year": item.get("publication_year"),
                "venue": venue,
                "openalex_id": item.get("id"),
                "abstract": _reconstruct_openalex_abstract(item.get("abstract_inverted_index")),
            }
        )
    return {"source": "openalex", "results": results}
