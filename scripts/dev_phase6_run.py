"""Phase 6 dev artifact generator — batch PaperCard construction.

Run with:
  C:/Users/lenovo/.conda/envs/ailab/python.exe -u scripts/dev_phase6_run.py

Useful emergency options:
  --max-papers 10       smoke run over the first selected papers
  --disable-fulltext    generate all cards from Phase 5 abstract-level extraction
  --sleep-seconds 1     pause between papers when full text is enabled
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any

from src.agents.researcher import build_paper_card, write_papers_index
from src.memory.paper_card import read_paper_card
from src.memory.state_log import append_state

REPO_ROOT = Path(__file__).resolve().parents[1]
PHASE4_DIR = REPO_ROOT / "runs" / "dev-phase4"
PHASE5_DIR = REPO_ROOT / "runs" / "dev-phase5"
OUT_DIR = REPO_ROOT / "runs" / "dev-phase6"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 6] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_tier_b(path: Path) -> list[dict[str, Any]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, list):
        raise ValueError(f"{path} must contain a JSON array")
    return obj


def validate_cards(run_dir: Path) -> dict[str, Any]:
    cards = []
    errors: list[str] = []
    for path in sorted((run_dir / "paper_cards").glob("*.md")):
        try:
            cards.append(read_paper_card(path.stem, run_dir))
        except Exception as e:  # noqa: BLE001 - validation should report all bad files
            errors.append(f"{path.name}: {e!r}")
    return {
        "card_count": len(cards),
        "fulltext_count": sum(1 for c in cards if c.evidence_level == "fulltext"),
        "abstract_only_count": sum(1 for c in cards if c.evidence_level == "abstract_only"),
        "degraded_count": sum(1 for c in cards if c.degradation_reason),
        "missing_findings": [c.bibkey for c in cards if not c.key_findings][:20],
        "parse_errors": errors,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-papers", type=int, default=0)
    parser.add_argument("--disable-fulltext", action="store_true")
    parser.add_argument("--sleep-seconds", type=float, default=0)
    parser.add_argument("--overwrite-status", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    selected_path = PHASE5_DIR / "selected_papers.jsonl"
    tier_b_path = PHASE5_DIR / "tier_b_promotion_list.json"
    outline_path = PHASE4_DIR / "outline.json"
    if not selected_path.exists() or not tier_b_path.exists() or not outline_path.exists():
        raise FileNotFoundError(
            "Phase 6 requires runs/dev-phase5/selected_papers.jsonl, "
            "runs/dev-phase5/tier_b_promotion_list.json, and runs/dev-phase4/outline.json"
        )

    selected = load_jsonl(selected_path)
    tier_b = load_tier_b(tier_b_path)
    outline = json.loads(outline_path.read_text(encoding="utf-8"))
    papers = selected[: args.max_papers] if args.max_papers else selected
    tier_b_doc_ids = {p["doc_id"] for p in tier_b if p.get("doc_id")}
    status_path = OUT_DIR / "research_status.jsonl"
    if args.overwrite_status and status_path.exists():
        status_path.unlink()

    log(
        "load_inputs",
        bool(selected) and bool(outline.get("sections")),
        f"selected={len(selected)}, tier_b={len(tier_b)}, processing={len(papers)}",
    )

    for idx, paper in enumerate(papers, start=1):
        status = await build_paper_card(
            paper,
            outline,
            OUT_DIR,
            tier_b_doc_ids,
            enable_fulltext=not args.disable_fulltext,
        )
        status["index"] = idx
        status["total"] = len(papers)
        append_jsonl(status_path, status)
        print(
            f"[Phase 6] {idx}/{len(papers)} {status['bibkey']} -> "
            f"{status['status']}, evidence={status['evidence_level']}, fulltext={status.get('fulltext_status')}"
        )
        if args.sleep_seconds > 0 and idx < len(papers):
            await asyncio.sleep(args.sleep_seconds)

    index = write_papers_index(OUT_DIR)
    validation = validate_cards(OUT_DIR)
    save_json(OUT_DIR / "paper_card_validation.json", validation)
    save_json(OUT_DIR / "papers_index_summary.json", {k: len(v) for k, v in index.items()})
    expected_min = min(len(papers), max(50, int(len(selected) * 0.9))) if not args.max_papers else len(papers)
    cards_ok = validation["card_count"] >= expected_min and not validation["parse_errors"]
    findings_ok = len(validation["missing_findings"]) == 0
    log(
        "validate_paper_cards",
        cards_ok and findings_ok,
        (
            f"cards={validation['card_count']}, fulltext={validation['fulltext_count']}, "
            f"abstract={validation['abstract_only_count']}, degraded={validation['degraded_count']}, "
            f"missing_findings={len(validation['missing_findings'])}, parse_errors={len(validation['parse_errors'])}"
        ),
    )

    success = all(c["ok"] for c in checks.values())
    save_json(
        OUT_DIR / "phase6_log.json",
        {
            "phase": 6,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": {
                "selected_papers": len(selected),
                "tier_b_papers": len(tier_b),
                "processed_papers": len(papers),
                "fulltext_enabled": not args.disable_fulltext,
            },
            "outputs_summary": checks,
            "validation": validation,
            "artifacts": {
                "paper_cards": "runs/dev-phase6/paper_cards/",
                "research_status": "runs/dev-phase6/research_status.jsonl",
                "papers_index": "runs/dev-phase6/papers_index.json",
                "paper_card_validation": "runs/dev-phase6/paper_card_validation.json",
            },
            "success": success,
        },
    )
    append_state(
        OUT_DIR,
        "Phase6",
        f"Researcher produced {validation['card_count']} paper cards ({validation['fulltext_count']} fulltext)",
        "Phase7 full draft writing",
    )
    print(f"[Phase 6] all checks complete, success={success}")


if __name__ == "__main__":
    asyncio.run(main())
