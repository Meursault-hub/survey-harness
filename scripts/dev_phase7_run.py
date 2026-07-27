"""Phase 7 dev artifact generator — full-section draft writing.

Run with:
  C:/Users/lenovo/.conda/envs/ailab/python.exe -u scripts/dev_phase7_run.py

Useful options:
  --section-id sec-1      write only one section for smoke/debug
  --overwrite             regenerate existing draft_sections/sec-X.md
  --sleep-seconds 10      pause between model calls to avoid Intern rate limits
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from typing import Any

from src.agents.writer import draft_section, load_cards_for_section, section_summary, validate_writer_output
from src.memory.state_log import append_state
from src.memory.word_budget import generate_word_budget, read_word_budget_csv, uncited_ratio, write_word_budget_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
PHASE4_DIR = REPO_ROOT / "runs" / "dev-phase4"
PHASE5_DIR = REPO_ROOT / "runs" / "dev-phase5"
PHASE6_DIR = REPO_ROOT / "runs" / "dev-phase6"
OUT_DIR = REPO_ROOT / "runs" / "dev-phase7"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 7] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def copy_phase6_cards_if_needed() -> None:
    """Phase 7 run_dir needs paper_cards and papers_index because Writer helpers read
    cards relative to the active run dir."""
    import shutil

    src_cards = PHASE6_DIR / "paper_cards"
    dst_cards = OUT_DIR / "paper_cards"
    dst_cards.mkdir(parents=True, exist_ok=True)
    for path in src_cards.glob("*.md"):
        target = dst_cards / path.name
        if not target.exists() or path.stat().st_mtime > target.stat().st_mtime:
            shutil.copy2(path, target)
    for name in ("papers_index.json", "paper_card_validation.json"):
        src = PHASE6_DIR / name
        if src.exists():
            shutil.copy2(src, OUT_DIR / name)


def existing_section_result(section_id: str) -> dict[str, Any] | None:
    path = OUT_DIR / "draft_sections" / f"{section_id}.md"
    if not path.exists():
        return None
    markdown = path.read_text(encoding="utf-8")
    return validate_writer_output({"markdown": markdown, "claims": [], "used_bibkeys": []}, section_id, allowed_bibkeys=set())


def validate_all_outputs(sections: list[dict[str, Any]], budget_rows: list[dict[str, Any]]) -> dict[str, Any]:
    draft_dir = OUT_DIR / "draft_sections"
    all_used: set[str] = set()
    per_section: dict[str, Any] = {}
    process_leak_patterns = re.compile(r"\b(deduplication|relevance scoring|word budget|paper card|selected papers)\b", re.I)
    placeholders = re.compile(r"\b(TODO|TBD|placeholder|insert citation)\b", re.I)
    for section in sections:
        section_id = section["id"]
        path = draft_dir / f"{section_id}.md"
        markdown = path.read_text(encoding="utf-8") if path.exists() else ""
        result = validate_writer_output({"markdown": markdown, "claims": [], "used_bibkeys": []}, section_id, allowed_bibkeys=set())
        all_used.update(result["used_bibkeys"])
        per_section[section_id] = {
            "exists": path.exists(),
            "word_count": result["word_count"],
            "citation_count": result["citation_count"],
            "has_process_leak": bool(process_leak_patterns.search(markdown)),
            "has_placeholder": bool(placeholders.search(markdown)),
        }
    return {
        "sections": per_section,
        "section_count": sum(1 for s in per_section.values() if s["exists"]),
        "total_word_count": sum(s["word_count"] for s in per_section.values()),
        "total_unique_citations": len(all_used),
        "uncited_ratio": uncited_ratio(budget_rows, all_used),
        "problem_sections": [
            sid for sid, item in per_section.items()
            if (not item["exists"]) or item["word_count"] < 250 or item["citation_count"] < 3 or item["has_process_leak"] or item["has_placeholder"]
        ],
    }


def is_rate_limit_error(error: Exception) -> bool:
    text = repr(error)
    return "-20048" in text or "请求过于频繁" in text or "rate" in text.lower()


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--section-id", default="")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--sleep-seconds", type=float, default=10)
    parser.add_argument("--rate-limit-sleep-seconds", type=float, default=10)
    parser.add_argument("--rate-limit-retries", type=int, default=2)
    parser.add_argument("--max-cards-per-section", type=int, default=15)
    parser.add_argument("--overwrite-status", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    copy_phase6_cards_if_needed()

    outline = json.loads((PHASE4_DIR / "outline.json").read_text(encoding="utf-8"))
    selected = load_jsonl(PHASE5_DIR / "selected_papers.jsonl")
    budget_path = OUT_DIR / "word_budget.csv"
    if not budget_path.exists() or args.overwrite:
        write_word_budget_csv(generate_word_budget(outline, selected), OUT_DIR)
    budget_rows = read_word_budget_csv(budget_path)
    log("prepare_inputs", bool(outline.get("sections")) and bool(budget_rows), f"sections={len(outline.get('sections', []))}, budget_rows={len(budget_rows)}")

    status_path = OUT_DIR / "writer_status.jsonl"
    if args.overwrite_status and status_path.exists():
        status_path.unlink()

    sections = outline.get("sections", [])
    if args.section_id:
        sections = [s for s in sections if s["id"] == args.section_id]
        if not sections:
            raise KeyError(f"section_id {args.section_id!r} not found in outline")

    previous_summary = ""
    for idx, section in enumerate(sections, start=1):
        section_id = section["id"]
        draft_path = OUT_DIR / "draft_sections" / f"{section_id}.md"
        if draft_path.exists() and not args.overwrite:
            existing = existing_section_result(section_id)
            append_jsonl(status_path, {"section_id": section_id, "status": "skipped_existing", **(existing or {})})
            previous_summary = section_summary(draft_path.read_text(encoding="utf-8"))
            print(f"[Phase 7] {idx}/{len(sections)} {section_id} -> skipped_existing")
            continue

        section_budget = [r for r in budget_rows if r["section_id"] == section_id]
        cards = load_cards_for_section(section_id, OUT_DIR, section_budget, max_cards=args.max_cards_per_section)
        if not cards:
            append_jsonl(status_path, {"section_id": section_id, "status": "no_cards"})
            print(f"[Phase 7] {idx}/{len(sections)} {section_id} -> no_cards")
            continue
        try:
            result = None
            for attempt in range(args.rate_limit_retries + 1):
                try:
                    result = await draft_section(section, cards, section_budget, previous_summary)
                    break
                except Exception as e:
                    if not is_rate_limit_error(e) or attempt >= args.rate_limit_retries:
                        raise
                    append_jsonl(
                        status_path,
                        {
                            "section_id": section_id,
                            "status": "rate_limited_sleep",
                            "attempt": attempt + 1,
                            "sleep_seconds": args.rate_limit_sleep_seconds,
                            "error": repr(e),
                        },
                    )
                    print(
                        f"[Phase 7] {section_id} rate limited; sleeping "
                        f"{args.rate_limit_sleep_seconds}s before retry {attempt + 1}/{args.rate_limit_retries}"
                    )
                    await asyncio.sleep(args.rate_limit_sleep_seconds)
            if result is None:
                raise RuntimeError(f"{section_id} produced no writer result")
            from src.agents.writer import write_draft_outputs

            write_draft_outputs(result, OUT_DIR)
            previous_summary = section_summary(result["markdown"])
            status = {
                "section_id": section_id,
                "status": "written",
                "input_cards": len(cards),
                "word_count": result["word_count"],
                "citation_count": result["citation_count"],
                "used_bibkeys": result["used_bibkeys"],
                "unknown_bibkeys": result["unknown_bibkeys"],
            }
        except Exception as e:  # noqa: BLE001 - status log should capture model failures
            status = {"section_id": section_id, "status": "error", "error": repr(e), "input_cards": len(cards)}
        append_jsonl(status_path, status)
        print(
            f"[Phase 7] {idx}/{len(sections)} {section_id} -> {status['status']}, "
            f"cards={status.get('input_cards')}, words={status.get('word_count')}, cites={status.get('citation_count')}"
        )
        if args.sleep_seconds > 0 and idx < len(sections):
            await asyncio.sleep(args.sleep_seconds)

    validation = validate_all_outputs(outline.get("sections", []), budget_rows)
    save_json(OUT_DIR / "draft_validation.json", validation)
    success = validation["section_count"] >= len(outline.get("sections", [])) and not validation["problem_sections"]
    log(
        "validate_drafts",
        success,
        (
            f"sections={validation['section_count']}, words={validation['total_word_count']}, "
            f"unique_cites={validation['total_unique_citations']}, problems={validation['problem_sections']}"
        ),
    )
    save_json(
        OUT_DIR / "phase7_log.json",
        {
            "phase": 7,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": {
                "sections": len(outline.get("sections", [])),
                "selected_papers": len(selected),
                "budget_rows": len(budget_rows),
            },
            "outputs_summary": checks,
            "validation": validation,
            "artifacts": {
                "word_budget": "runs/dev-phase7/word_budget.csv",
                "draft_sections": "runs/dev-phase7/draft_sections/",
                "claims": "runs/dev-phase7/claims/",
                "writer_status": "runs/dev-phase7/writer_status.jsonl",
                "draft_validation": "runs/dev-phase7/draft_validation.json",
            },
            "success": success,
        },
    )
    append_state(
        OUT_DIR,
        "Phase7",
        f"Writer produced {validation['section_count']} sections, {validation['total_word_count']} words, {validation['total_unique_citations']} unique citations",
        "Phase8 figures and PDF assembly",
    )
    print(f"[Phase 7] all checks complete, success={success}")


if __name__ == "__main__":
    asyncio.run(main())
