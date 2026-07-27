"""Ties Stage 0-6 together. The only module that "knows" the survey-generation business
process — src/core/* stays task-agnostic. See 设计框架.md §3.2 for the full stage
diagram, §3.3 for concurrency, §3.4 for the Plan-mode checkpoint, §3.6 for Live/Recorded
demo mode.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


async def run_survey_pipeline(
    topic: str,
    run_dir: Path,
    scale_tier: str = "comprehensive",
    auto_approve_plan: bool = False,
) -> dict[str, Any]:
    """Stage 0 intake -> Stage 1 planner (+ optional plan-mode confirmation gate) ->
    Stage 2a corpus builder -> Stage 2b researcher (concurrent, per §18.4) ->
    Stage 3 writer (pipelined per section) -> Stage 4 verifier (pipelined, not a
    barrier) -> Stage 5a illustrator (figure generation, Intern-S2 reasoning +
    gpt-image-2 rendering, §11.1) -> Stage 5b editor (assemble + compile) ->
    Stage 6 reporting (eval_log.jsonl + report.json, §9). Git-snapshots the workspace
    after each successful stage (§7.1)."""
    raise NotImplementedError
