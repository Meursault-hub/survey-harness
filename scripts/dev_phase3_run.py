"""Phase 3 dev artifact generator — real HTTP calls against Sciverse, MinerU, and
OpenAlex (no mocks), per 代码构建计划.md Phase 3. The two things this MUST prove, not
just exercise the happy path of:
  1. Sciverse full-text reading actually degrades gracefully on a 404
     (CONTENT_NOT_FOUND is common, not an error — skills/literature-search-playbook).
  2. A real PDF makes it all the way through MinerU's submit -> poll -> download ->
     unzip pipeline into a human-readable full.md + content_list.json.

Run with: /c/Users/lenovo/.conda/envs/ailab/python.exe scripts/dev_phase3_run.py
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from src.tools.mineru_tools import check_pdf_task, parse_pdf
from src.tools.sciverse_tools import get_citation_network, read_paper_fulltext, search_literature
from src.tools.web_fallback_tools import web_search_fallback

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "runs" / "dev-phase3"

TOPIC_QUERY = "retrieval augmented generation for scientific literature"
ARXIV_PDF_URL = "https://arxiv.org/pdf/2402.14207"  # STORM (Shao et al., NAACL 2024) — small, public, directly relevant

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 3] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


async def run_semantic_search() -> dict[str, Any]:
    result = await search_literature(TOPIC_QUERY, mode="semantic", top_k=15)
    save_json(OUT_DIR / "search_literature_semantic.json", result)
    ok = "hits" in result and len(result["hits"]) > 0
    log("search_literature_semantic", ok, f"{len(result.get('hits', []))} hits")
    return result


async def run_structured_search() -> dict[str, Any]:
    result = await search_literature(
        TOPIC_QUERY,
        mode="structured",
        filters=[{"field": "publication_published_year", "operator": "FILTER_OP_GTE", "value": 2020}],
        top_k=10,
    )
    save_json(OUT_DIR / "search_literature_structured.json", result)
    ok = "results" in result
    log("search_literature_structured", ok, f"{len(result.get('results', []))} results")
    return result


async def run_fulltext_success_and_404(semantic_result: dict[str, Any]) -> None:
    hits = semantic_result.get("hits", [])
    success_case: dict[str, Any] | None = None
    notfound_case: dict[str, Any] | None = None

    for hit in hits[:15]:
        doc_id = hit.get("doc_id")
        if not doc_id or len(doc_id) != 64:
            continue
        result = await read_paper_fulltext(doc_id, max_chars=3000)
        if result.get("status") == "OK" and success_case is None:
            success_case = {"doc_id": doc_id, "title": hit.get("title"), "result": result}
        elif result.get("status") == "NO_FULLTEXT_AVAILABLE" and notfound_case is None:
            notfound_case = {"doc_id": doc_id, "title": hit.get("title"), "result": result}
        if success_case and notfound_case:
            break

    if success_case:
        save_json(OUT_DIR / "read_fulltext_success.json", success_case)
    log("read_fulltext_success", success_case is not None, (success_case or {}).get("title", "none found among candidates"))

    if notfound_case is None:
        # Real data didn't happen to include a 404 among the sampled hits — force one
        # with a well-formed-but-nonexistent 64-char doc_id so this required negative
        # path still gets a real, on-the-wire verification instead of being skipped.
        forced_doc_id = "0" * 64
        forced_result = await read_paper_fulltext(forced_doc_id, max_chars=3000)
        notfound_case = {"doc_id": forced_doc_id, "title": "(forced — no organic 404 among sampled hits)", "result": forced_result}

    save_json(OUT_DIR / "read_fulltext_404_fallback.json", notfound_case)
    fallback_ok = notfound_case["result"].get("status") == "NO_FULLTEXT_AVAILABLE"
    log("read_fulltext_404_fallback", fallback_ok, notfound_case["title"])


async def run_citation_network_bonus(structured_result: dict[str, Any]) -> None:
    results = structured_result.get("results", [])
    unique_id = next((r.get("unique_id") for r in results if r.get("unique_id")), None)
    if not unique_id:
        log("get_citation_network_bonus", False, "no unique_id available in structured results, skipped")
        return
    result = await get_citation_network(unique_id, relation="REFERENCES", page=1, page_size=10)
    save_json(OUT_DIR / "get_citation_network_bonus.json", result)
    log("get_citation_network_bonus", "items" in result, f"{len(result.get('items', []))} items")


async def run_openalex_fallback_bonus() -> None:
    result = await web_search_fallback(TOPIC_QUERY, source="openalex", top_k=5)
    save_json(OUT_DIR / "web_search_fallback_openalex.json", result)
    ok = "results" in result and len(result["results"]) > 0
    log("web_search_fallback_openalex", ok, f"{len(result.get('results', []))} results")


async def run_mineru_parse() -> None:
    submit = await parse_pdf(url=ARXIV_PDF_URL, data_id="storm-2402.14207")
    if "batch_id" not in submit:
        save_json(OUT_DIR / "mineru_submit_error.json", submit)
        log("mineru_parse_pdf", False, f"submit failed: {submit}")
        return

    batch_id = submit["batch_id"]
    download_dir = OUT_DIR / "mineru_parse_result"
    poll_budget_seconds = 180
    poll_interval_seconds = 8
    waited = 0.0
    final: dict[str, Any] = {"state": "unknown"}

    while waited < poll_budget_seconds:
        final = await check_pdf_task(batch_id, download_dir)
        state = final.get("state")
        print(f"[Phase 3] mineru poll -> state={state}, waited={waited:.0f}s")
        if state in ("done", "failed"):
            break
        await asyncio.sleep(poll_interval_seconds)
        waited += poll_interval_seconds

    save_json(OUT_DIR / "mineru_check_result.json", {"batch_id": batch_id, **final})
    ok = final.get("state") == "done" and final.get("markdown_path") and final.get("content_list_path")
    log("mineru_parse_pdf", ok, f"state={final.get('state')}, waited={waited:.0f}s")


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    semantic_result = await run_semantic_search()
    structured_result = await run_structured_search()
    await run_fulltext_success_and_404(semantic_result)
    await run_citation_network_bonus(structured_result)
    await run_openalex_fallback_bonus()
    await run_mineru_parse()

    success = all(c["ok"] for c in checks.values())
    save_json(
        OUT_DIR / "phase3_log.json",
        {
            "phase": 3,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": f"query={TOPIC_QUERY!r}, mineru_pdf={ARXIV_PDF_URL!r}",
            "outputs_summary": checks,
            "success": success,
        },
    )
    print(f"[Phase 3] all checks complete, success={success}")


if __name__ == "__main__":
    asyncio.run(main())
