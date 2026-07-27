"""Sciverse-backed tools: search_literature, read_paper_fulltext, get_citation_network,
get_resource. See 设计框架.md §4.1 and 资料.md §4 for the underlying REST contract
(agentic-search vs meta-search filter syntax, doc_id vs unique_id, 64-char doc_id, /content
404 handling).

Tier A batch scoring (设计框架.md §18.1) does NOT live here — it is a model-reasoning
step over the title/abstract table these tools return, orchestrated by
src/agents/corpus_builder.py, not a network call of its own.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from config.settings import HarnessSettings
from src.core.tool_registry import error_envelope
from src.tools.http_client import guarded_request

SCIVERSE_BASE_URL = "https://api.sciverse.space"
_VALID_RELATIONS = {"CITATIONS", "REFERENCES", "RELATED_WORKS"}


def _auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {HarnessSettings.from_env().sciverse_token}"}


def _http_error(response, action: str) -> dict[str, Any]:
    error_type = "rate_limited" if response.status_code == 429 else "network"
    retriable = response.status_code == 429 or response.status_code >= 500
    return error_envelope(
        error_type, f"{action} failed: HTTP {response.status_code}: {response.text[:500]}", retriable=retriable
    )


async def search_literature(
    query: str, mode: str = "semantic", filters: dict[str, Any] | None = None, top_k: int = 20
) -> dict[str, Any]:
    """mode="semantic" -> Sciverse /agentic-search (nested filter object).
    mode="structured" -> Sciverse /meta-search (array filters + FILTER_OP_* operators).
    Never mix the two filter syntaxes — see 资料.md §4.9."""
    if mode == "semantic":
        payload: dict[str, Any] = {"query": query, "top_k": top_k, "retrieval": "hybrid"}
        if filters:
            payload["filters"] = filters
        response = await guarded_request(
            "POST", f"{SCIVERSE_BASE_URL}/agentic-search", headers=_auth_headers(), json=payload, timeout=15
        )
        if response.status_code != 200:
            return _http_error(response, "Sciverse /agentic-search")
        body = response.json()
        return {"mode": "semantic", "hits": body.get("hits", [])}

    if mode == "structured":
        payload = {"page": 1, "page_size": top_k}
        if query:
            # meta-search allows combining a keyword `query` with structured `filters`
            # — the one thing to never combine is `query` + an explicit `sort` (资料.md
            # §4.4). We have no `sort` parameter yet, so that conflict cannot arise here.
            payload["query"] = query
        if filters:
            payload["filters"] = filters
        response = await guarded_request(
            "POST", f"{SCIVERSE_BASE_URL}/meta-search", headers=_auth_headers(), json=payload, timeout=15
        )
        if response.status_code != 200:
            return _http_error(response, "Sciverse /meta-search")
        body = response.json()
        return {"mode": "structured", "results": body.get("results", []), "total": body.get("total")}

    return error_envelope("invalid_args", f"mode must be 'semantic' or 'structured', got {mode!r}", retriable=False)


async def read_paper_fulltext(doc_id: str, max_chars: int = 20000) -> dict[str, Any]:
    """Loops Sciverse /content via next_offset until more=false or max_chars reached.
    doc_id MUST be the full 64-char sha256 — validate length before calling, never
    truncate (资料.md §4.5). On 404, return a structured NO_FULLTEXT_AVAILABLE signal so
    the caller can degrade to abstract+chunk evidence."""
    if len(doc_id) != 64:
        return error_envelope(
            "invalid_args", f"doc_id must be a 64-character sha256 hash, got {len(doc_id)} chars: {doc_id!r}", retriable=False
        )

    chunks: list[str] = []
    offset = 0
    limit = 4000
    while True:
        response = await guarded_request(
            "GET",
            f"{SCIVERSE_BASE_URL}/content",
            headers=_auth_headers(),
            params={"doc_id": doc_id, "offset": offset, "limit": limit},
            timeout=15,
        )
        if response.status_code == 404:
            # Expected, common outcome (skills/literature-search-playbook/SKILL.md) —
            # not a tool failure, so this is a plain result, not an error_envelope.
            return {"status": "NO_FULLTEXT_AVAILABLE", "doc_id": doc_id}
        if response.status_code != 200:
            return _http_error(response, "Sciverse /content")

        body = response.json()
        chunks.append(body.get("text", ""))
        total_chars = sum(len(c) for c in chunks)
        if not body.get("more") or total_chars >= max_chars:
            break
        next_offset = body.get("next_offset")
        if next_offset is None or next_offset <= offset:
            break  # defensive: never spin forever if the API stops advancing offset
        offset = next_offset

    full_text = "".join(chunks)
    return {
        "status": "OK",
        "doc_id": doc_id,
        "text": full_text[:max_chars],
        "truncated": len(full_text) > max_chars,
    }


async def get_citation_network(
    unique_id: str, relation: str = "CITATIONS", page: int = 1, page_size: int = 25
) -> dict[str, Any]:
    """relation in {CITATIONS, REFERENCES, RELATED_WORKS}. Uses unique_id (from
    meta-search), NOT doc_id — see 资料.md §4.6."""
    if relation not in _VALID_RELATIONS:
        return error_envelope(
            "invalid_args", f"relation must be one of {sorted(_VALID_RELATIONS)}, got {relation!r}", retriable=False
        )
    payload = {"unique_id": unique_id, "relation": relation, "page": page, "page_size": page_size}
    response = await guarded_request(
        "POST", f"{SCIVERSE_BASE_URL}/meta-paper-relations", headers=_auth_headers(), json=payload, timeout=15
    )
    if response.status_code != 200:
        return _http_error(response, "Sciverse /meta-paper-relations")
    body = response.json()
    # Response key naming isn't pinned down by 资料.md — parse defensively (protobuf-style
    # JSON omits zero-valued fields) rather than assuming one exact key.
    items = body.get("items") or body.get("results") or body.get("data") or []
    return {"relation": relation, "items": items}


async def get_resource(file_name: str, output_path: Path) -> dict[str, Any]:
    """Downloads a figure/table binary referenced from Sciverse full text and writes it
    to output_path. Returns a dict (not raw bytes) so this matches every other tool's
    ToolRegistry.dispatch() contract (设计框架.md §4.2) — the original stub's `-> bytes`
    signature predates that convention; fixed here, see LESSONS.md Phase 3."""
    response = await guarded_request(
        "GET", f"{SCIVERSE_BASE_URL}/resource", headers=_auth_headers(), params={"file_name": file_name}, timeout=20
    )
    if response.status_code == 404:
        return error_envelope("not_found", f"Sciverse /resource has no file named {file_name!r}", retriable=False)
    if response.status_code != 200:
        return _http_error(response, "Sciverse /resource")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(response.content)
    return {"file_name": file_name, "path": str(output_path), "bytes_written": len(response.content)}
