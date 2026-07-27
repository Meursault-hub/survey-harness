"""Phase 1 dev artifact generator — runs the real Agent Loop kernel
(src/core/agent_loop.py) against the REAL Intern-S2 provider with one deliberately
trivial tool (add_numbers), producing a genuine, human-readable transcript that proves
the whole state machine — model call -> tool_calls -> tool-role message -> final answer
— works end to end against the live API, not just against tests/test_agent_loop_calculator.py's
scripted mock. See 代码构建计划.md Phase 1.

Run with: /c/Users/lenovo/.conda/envs/ailab/python.exe scripts/dev_phase1_run.py
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from src.core.agent_loop import StageContext, run_stage
from src.core.tool_registry import ToolRegistry, ToolSpec
from src.providers.intern_s2 import InternS2Provider

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "runs" / "dev-phase1"


async def add_numbers(a: int, b: int) -> dict[str, Any]:
    return {"sum": a + b}


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="add_numbers",
            description="Add two integers and return their sum. Use this whenever asked to compute a sum — do not compute it yourself.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer", "description": "first addend"},
                    "b": {"type": "integer", "description": "second addend"},
                },
                "required": ["a", "b"],
            },
            handler=add_numbers,
            timeout_seconds=5,
        )
    )
    return registry


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    registry = build_registry()
    provider = InternS2Provider()

    ctx = StageContext(
        messages=[
            {
                "role": "system",
                "content": "You are a calculator agent. Use the add_numbers tool to compute any sum; never compute it yourself.",
            },
            {"role": "user", "content": "What is 17 + 25?"},
        ],
        tool_names=["add_numbers"],
        max_turns=6,
    )

    result = await run_stage(ctx, provider, registry)

    (OUT_DIR / "agent_loop_transcript.json").write_text(
        json.dumps(
            {
                "messages": ctx.messages,
                "result": {"ok": result.ok, "content": result.content, "reason": result.reason},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    success = bool(result.ok and result.content and "42" in result.content)
    (OUT_DIR / "phase1_log.json").write_text(
        json.dumps(
            {
                "phase": 1,
                "timestamp_note": f"time.time()={time.time()}",
                "inputs_summary": "calculator agent, tool_names=[add_numbers], task='What is 17 + 25?', provider=InternS2 (real)",
                "outputs_summary": {
                    "ok": result.ok,
                    "content": result.content,
                    "reason": result.reason,
                    "num_messages": len(ctx.messages),
                },
                "success": success,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"[Phase 1] agent_loop_calculator -> {'ok' if success else 'fail'}, content={result.content!r}, reason={result.reason!r}")


if __name__ == "__main__":
    asyncio.run(main())
