"""STATE.md (per-run handoff log, 设计框架.md §5.2) and LESSONS.md (cross-run experience
memory, §5.1 L3) read/append.
"""
from __future__ import annotations

import time
from pathlib import Path


def _timestamp() -> str:
    # Real wall-clock time is exactly what a handoff log needs (§0.3's "developer can
    # use time.time()" convention) — this is a Python runtime module, not a Workflow
    # script, so there is no restriction against it here.
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


def append_state(run_dir: Path, stage: str, summary: str, next_step: str) -> None:
    """Appends one timestamped line: `[ts] Stage=... summary; next: ...`. Lets a fresh
    session resume without replaying the whole conversation history."""
    run_dir.mkdir(parents=True, exist_ok=True)
    with open(run_dir / "STATE.md", "a", encoding="utf-8") as f:
        f.write(f"[{_timestamp()}] Stage={stage} {summary}; next: {next_step}\n")


def append_lesson(repo_root: Path, lesson: str) -> None:
    """LESSONS.md stays short (<100 lines) — only append lessons that would change a
    future decision (设计框架.md §5.1)."""
    with open(repo_root / "LESSONS.md", "a", encoding="utf-8") as f:
        f.write(f"\n- [{_timestamp()}] {lesson}\n")


def load_lessons(repo_root: Path) -> str:
    path = repo_root / "LESSONS.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""
