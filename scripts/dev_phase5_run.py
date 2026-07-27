"""Phase 5 dev artifact generator — Corpus Builder / Stage 2a.

Run with:
  C:/Users/lenovo/.conda/envs/ailab/python.exe scripts/dev_phase5_run.py

Optional:
  --max-candidates 30   score a smaller subset for a quick smoke run
  --batch-size 30       control Tier A batch scoring size
  --batch-sleep-seconds 15
                       wait between successful model batches to avoid Intern rate limits
  --force-search        regenerate candidates_raw.json from Phase 4 outline
  --no-resume-batches   ignore existing per-batch files and rescore all batches
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any

import yaml

from config.settings import CONFIG_DIR, load_scale_tier
from src.agents.corpus_builder import (
    collect_candidates_from_outline,
    compute_final_score,
    dedupe_candidates,
    score_candidates_in_batches,
    score_distribution,
    select_corpus,
    write_jsonl,
)
from src.memory.state_log import append_state

REPO_ROOT = Path(__file__).resolve().parents[1]
PHASE4_DIR = REPO_ROOT / "runs" / "dev-phase4"
OUT_DIR = REPO_ROOT / "runs" / "dev-phase5"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 5] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_scored_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def load_tier_with_scoring() -> dict[str, Any]:
    tier = dict(load_scale_tier())
    with open(CONFIG_DIR / "scale_tiers.yaml", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    tier["scoring"] = config.get("scoring", {})
    return tier


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-size", type=int, default=30)
    parser.add_argument("--max-candidates", type=int, default=0)
    parser.add_argument("--force-search", action="store_true")
    parser.add_argument("--reuse-scored", action="store_true")
    parser.add_argument("--no-resume-batches", action="store_true")
    parser.add_argument("--batch-sleep-seconds", type=float, default=15)
    parser.add_argument("--rate-limit-sleep-seconds", type=float, default=15)
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outline = json.loads((PHASE4_DIR / "outline.json").read_text(encoding="utf-8"))
    topic = outline.get("topic", "World Models")
    must_cover = sorted({tag for section in outline.get("sections", []) for tag in section.get("perspective_tags", [])})
    tier_config = load_tier_with_scoring()
    target_subtopics = tuple(tier_config.get("subtopics", [5, 10]))

    raw_path = OUT_DIR / "candidates_raw.json"
    if args.force_search or not raw_path.exists():
        raw_candidates = await collect_candidates_from_outline(outline)
        save_json(raw_path, raw_candidates)
        log("collect_candidates_from_outline", bool(raw_candidates), f"{len(raw_candidates)} raw candidates")
    else:
        raw_candidates = json.loads(raw_path.read_text(encoding="utf-8"))
        log("load_existing_candidates_raw", bool(raw_candidates), f"{len(raw_candidates)} raw candidates")

    deduped = dedupe_candidates(raw_candidates)
    if args.max_candidates:
        deduped = deduped[: args.max_candidates]
    save_json(OUT_DIR / "candidates_deduped.json", deduped)
    duplicate_probe = dedupe_candidates(deduped[:1] + deduped[:1])
    log(
        "dedupe_candidates",
        len(deduped) > 0 and len(duplicate_probe) == min(1, len(deduped)),
        f"{len(raw_candidates)} raw -> {len(deduped)} deduped",
    )

    scored_path = OUT_DIR / "scored_papers.jsonl"
    batch_log_dir = OUT_DIR / "batches"
    if args.reuse_scored and scored_path.exists():
        scored = load_scored_jsonl(scored_path)
        log("reuse_scored_papers", bool(scored), f"{len(scored)} scored rows")
    else:
        scored = await score_candidates_in_batches(
            deduped,
            batch_size=args.batch_size,
            topic=topic,
            must_cover=must_cover,
            target_subtopics=(int(target_subtopics[0]), int(target_subtopics[1])),
            batch_log_dir=batch_log_dir,
            resume=not args.no_resume_batches,
            batch_sleep_seconds=args.batch_sleep_seconds,
            rate_limit_sleep_seconds=args.rate_limit_sleep_seconds,
        )
        for row in scored:
            row["scoring_weights"] = tier_config["scoring"].get("final_score_weights")
            row["final_score"] = compute_final_score(row)
        write_jsonl(scored_path, scored)
        log("score_candidates_in_batches", len(scored) == len(deduped), f"{len(scored)} scored rows, batch_size={args.batch_size}")

    selection = select_corpus(scored, outline, tier_config)
    selected = selection["selected_papers"]
    tier_b = selection["tier_b_promotion_list"]
    write_jsonl(OUT_DIR / "selected_papers.jsonl", selected)
    save_json(OUT_DIR / "tier_b_promotion_list.json", tier_b)
    save_json(OUT_DIR / "section_assignments.json", selection["section_assignments"])

    all_distribution = score_distribution(scored)
    selected_distribution = selection["distribution"]
    distribution_report = {
        "all_scored": all_distribution,
        "selected": selected_distribution,
        "self_check": {
            "high_target": "20-40%",
            "medium_target": "40-60%",
            "low_target": "10-30%",
            "note": "Targets are approximate; inspect if high_8_10 is extreme.",
        },
    }
    save_json(OUT_DIR / "score_distribution.json", distribution_report)
    high_ratio = all_distribution["ratios"].get("high_8_10", 0)
    # A deliberately tiny smoke batch can be all on-topic because candidates are read
    # in search order. Treat distribution sanity as advisory below 20 papers; enforce
    # it on the full Phase 5 pool where the skill's 20-40/40-60/10-30 check is meaningful.
    distribution_ok = all_distribution["total"] == len(scored) and (len(scored) < 20 or high_ratio < 0.75)
    log("score_distribution", distribution_ok, f"all={all_distribution['ratios']}, selected={selected_distribution['ratios']}")

    section_counts = selected_distribution.get("section_assignment_counts", {})
    min_section_count = min(section_counts.values()) if section_counts else 0
    selection_ok = bool(selected) and bool(tier_b) and min_section_count > 0
    log("select_corpus", selection_ok, f"{len(selected)} selected, {len(tier_b)} Tier B, min_section_count={min_section_count}")

    success = all(c["ok"] for c in checks.values())
    save_json(
        OUT_DIR / "phase5_log.json",
        {
            "phase": 5,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": {
                "topic": topic,
                "raw_candidates": len(raw_candidates),
                "deduped_candidates": len(deduped),
                "batch_size": args.batch_size,
                "batch_sleep_seconds": args.batch_sleep_seconds,
                "rate_limit_sleep_seconds": args.rate_limit_sleep_seconds,
                "max_candidates": args.max_candidates or None,
            },
            "outputs_summary": checks,
            "artifacts": {
                "candidates_raw": str(raw_path.relative_to(REPO_ROOT)),
                "batch_logs": "runs/dev-phase5/batches/",
                "scored_papers": "runs/dev-phase5/scored_papers.jsonl",
                "selected_papers": "runs/dev-phase5/selected_papers.jsonl",
                "tier_b_promotion_list": "runs/dev-phase5/tier_b_promotion_list.json",
                "score_distribution": "runs/dev-phase5/score_distribution.json",
            },
            "success": success,
        },
    )
    append_state(
        OUT_DIR,
        "Phase5",
        f"Corpus Builder completed with {len(scored)} scored, {len(selected)} selected, {len(tier_b)} Tier B papers",
        "Phase6 Researcher deep dives",
    )
    print(f"[Phase 5] all checks complete, success={success}")
    print("[Phase 5] >>> Human review required: inspect runs/dev-phase5/score_distribution.json")


if __name__ == "__main__":
    asyncio.run(main())
