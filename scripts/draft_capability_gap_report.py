"""Stage 6b: optionally drafts the "Intern-S2-Preview capability gaps and improvement
suggestions" prose for the competition's submission form. See 设计框架.md §3.2 Stage 6,
skills/capability-gap-reporting/SKILL.md, and prompt设计.md §capability-gap-report.

This is a draft for a human to review and transcribe into the actual form — it never
submits anything itself.

Usage: python scripts/draft_capability_gap_report.py runs/<run_id>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.analyze_eval_log import load_jsonl, summarize_process_reliability
from src.prompts.templates import capability_gap_report_task

PRE_REGISTERED_HYPOTHESES = [
    "Preview-stage instability may cause inconsistent behavior across calls (资料.md §2.4)",
    "Tool-call format (Qwen3-Coder-style nested XML under the hood) may be unstable, "
    "especially missing/malformed <tool_call> tags under long thinking traces",
    "thinking_mode default-on increases latency and token cost, compounded by the 30 rpm limit",
    "The model may be a science-domain specialist with less certain general-domain generalization",
    "CoT output field location (reasoning_content vs. inline <think> tags) is undocumented "
    "and must be empirically determined",
]


def draft_report(run_dir: Path) -> str:
    """Assembles the task prompt and returns it — wiring this to an actual Intern-S2
    call (via core.agent_loop + capability_gap_report_system.md +
    skills/capability-gap-reporting) is left for the implementation milestone; this
    function's contract is stable so that wiring is a small addition, not a rewrite."""
    eval_log_summary = summarize_process_reliability(load_jsonl(run_dir / "eval_log.jsonl"))
    report_json = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    lessons_path = run_dir.parent.parent / "LESSONS.md"
    lessons_md = lessons_path.read_text(encoding="utf-8") if lessons_path.exists() else ""
    return capability_gap_report_task(
        eval_log_summary, report_json, lessons_md, PRE_REGISTERED_HYPOTHESES
    )


def main() -> None:
    run_dir = Path(sys.argv[1])
    print(draft_report(run_dir))


if __name__ == "__main__":
    main()
