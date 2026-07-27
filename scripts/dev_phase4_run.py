"""Phase 4 dev artifact generator — the first time Intern-S2 makes a real business
decision in this pipeline: turning a one-line topic into intake.json, then into a full
outline.json (survey-outline-design skill, real search_literature/get_citation_network
tool calls). See 代码构建计划.md Phase 4.

Real topic for this project going forward: "World Models" (per project owner's
direction) — NOT 设计框架.md §3.5's generic default demo topic. That default topic
remains in src/agents/planner.py only as the documented empty-input fallback.

Run with: /c/Users/lenovo/.conda/envs/ailab/python.exe scripts/dev_phase4_run.py
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from src.agents.planner import generate_outline, normalize_task_intake

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "runs" / "dev-phase4"

REAL_TOPIC = "World Models"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 4] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    intake = await normalize_task_intake(REAL_TOPIC)
    save_json(OUT_DIR / "intake.json", intake)
    intake_ok = intake.get("scale_tier") in ("comprehensive", "standard", "focused") and bool(intake.get("must_cover"))
    log("normalize_task_intake", intake_ok, f"topic={intake.get('topic')!r}, scale_tier={intake.get('scale_tier')!r}, must_cover={intake.get('must_cover')}")

    outline = await generate_outline(intake, OUT_DIR)
    # generate_outline already wrote outline.json via outline_store.save_outline —
    # OUT_DIR/outline.json now exists as a side effect; no separate save_json call here.
    sections = outline.get("sections", [])
    section_count = len(sections)
    all_have_questions = all(bool(s.get("key_questions")) for s in sections)
    titles = [s.get("title") for s in sections]
    outline_ok = 5 <= section_count <= 12 and all_have_questions
    log(
        "generate_outline",
        outline_ok,
        f"{section_count} sections, all_have_key_questions={all_have_questions}, titles={titles}",
    )

    success = all(c["ok"] for c in checks.values())
    save_json(
        OUT_DIR / "phase4_log.json",
        {
            "phase": 4,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": f"raw_topic={REAL_TOPIC!r}",
            "outputs_summary": checks,
            "success": success,
        },
    )
    print(f"[Phase 4] all checks complete, success={success}")
    print("[Phase 4] >>> Human review required: read runs/dev-phase4/outline.json against")
    print("[Phase 4] >>> skills/survey-outline-design/references/mece-and-perspective-checklist.md")


if __name__ == "__main__":
    asyncio.run(main())
