---
name: literature-search-playbook
description: Use when searching for candidate papers via Sciverse (primary) or the OpenAlex/Crossref/arXiv fallback sources during the Researcher stage (Stage 2b) of the survey-generation pipeline. Covers the exact request/response shapes, the two Sciverse search endpoints' differing filter syntax, and the doc_id/unique_id/404 gotchas that otherwise silently corrupt a run.
---

# Literature Search Playbook

Loaded by: Researcher agent (`src/agents/researcher.py`), Corpus Builder's candidate
pool assembly (`src/agents/corpus_builder.py`). See 设计框架.md §3.2 Stage 2, §4.1.

## Which endpoint for which job

| Need | Endpoint | Notes |
| --- | --- | --- |
| Broad semantic recall for a research question | `POST /agentic-search` | Returns scored **chunks**, not just papers. `retrieval`: `hybrid` (default, vector+keyword) / `milvus` (vector only) / `es` (keyword only). |
| Precise structured filtering (year range, venue, citation count, sort) | `POST /meta-search` | Returns paper-level results. **Do not** pass both `query` and `sort` — if you want relevance ranking, drop `sort`. |
| Field discovery (what can I filter/sort on) | `GET /meta-catalog` | Cache this at startup; it rarely changes within a run. |
| Full text of a specific paper | `GET /content?doc_id=...` | See "Reading full text" below. |
| Citation graph (who cites this, what it cites) | `POST /meta-paper-relations` | Uses `unique_id`, **not** `doc_id`. |
| Figures/tables referenced in full text | `GET /resource?file_name=...` | |

## Filter syntax — the two endpoints are NOT interchangeable

`/agentic-search` filters are a **nested object** with range sub-objects:

```json
{"query": "retrieval augmented generation for scientific literature",
 "top_k": 20, "retrieval": "hybrid",
 "filters": {"lang": "en",
             "publication_published_year": {"gte": 2020, "lte": 2026},
             "citation_count": {"gte": 50}}}
```

`/meta-search` filters are an **array** of `{field, operator, value}` with fully-spelled
`FILTER_OP_*` operators (`FILTER_OP_EQ/NE/GT/GTE/LT/LTE/IN/NIN/CONTAINS/MATCH/MATCH_PHRASE`):

```json
{"filters": [{"field": "publication_published_year", "operator": "FILTER_OP_GTE", "value": 2022},
             {"field": "publication_venue_name_unified", "operator": "FILTER_OP_IN", "value": ["Nature", "Science"]}],
 "sort": [{"field": "citation_count", "order": "SORT_ORDER_DESC"}],
 "page": 1, "page_size": 10}
```

Mixing these two shapes is the single most common integration bug — implement them as
two distinct tool functions (`search_literature(mode="semantic"|"structured", ...)`,
see `src/tools/sciverse_tools.py`), never one "do everything" search tool.

## Reading full text — three things that will silently break your run

1. **`doc_id` is a 64-character sha256 hash. Never truncate it** (e.g. when logging or
   displaying it) — a truncated `doc_id` returns `404 CONTENT_NOT_FOUND` instead of an
   auth or validation error, which looks exactly like "this paper has no full text".
   Validate the length (`== 64`) in the tool wrapper before making the request.
2. The response field holding the article body is **`text`**, not `content`.
   `offset`/`limit` are counted in **Unicode code points**, not bytes — the default
   `limit` (700) is too small for survey work; use 2000-4000 and loop on `next_offset`
   until `more == false`.
3. **Having a `doc_id` does not guarantee full text is readable.** A meaningful fraction
   of papers return `404 CONTENT_NOT_FOUND` even though they were returned by search.
   Treat this as an expected, common outcome, not an error path to alarm on: catch it,
   set `paper_card.evidence_level = "abstract_only"`, and continue using the
   `abstract`/`chunk` text already returned by search as the evidence base for that
   paper (see `corpus-scoring-and-selection` skill — this is exactly what Tier A
   scoring already assumes).

## Citation graph — id mix-up

`/meta-paper-relations` takes `unique_id` (returned by `/meta-search`), **not**
`doc_id` (returned by `/agentic-search`/`/content`). If you only have a `doc_id`, you
generally need to resolve the paper via `/meta-search` first to obtain its `unique_id`
before calling `relation: CITATIONS | REFERENCES | RELATED_WORKS`.

## Fallback sources

When Sciverse coverage looks thin for a subtopic (few hits, or too many `abstract_only`
results for what should be a foundational area), fall back to `web_search_fallback`
(arXiv / Crossref / OpenAlex — see `src/tools/web_fallback_tools.py`). Sciverse is a new
platform; do not treat sparse results as "this subtopic has no literature" without
trying the fallback first.

## Rate limits and pagination

- Roughly 30 requests/minute/endpoint when unconfigured — retry on 429 with exponential
  backoff, do not hammer.
- `page * page_size <= 10000` — plan multi-page sweeps accordingly.
- protobuf-style JSON responses omit zero-valued fields and may render `int64` as a
  string — parse defensively (`.get()` with defaults, `int(x)` casts), don't assume a
  field is always present just because it appeared in one response.
