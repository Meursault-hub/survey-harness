"""Deterministic Agent Loop kernel tests using a scripted fake provider — no network
calls, no Intern-S2 quota spent, safe to run on every commit. See 代码构建计划.md Phase 1
and runs/dev-phase1/agent_loop_transcript.json for the companion real-Intern-S2 run that
exercises the same calculator tool end to end against the live API.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from src.core.agent_loop import StageContext, run_stage
from src.core.tool_registry import ToolRegistry, ToolSpec
from src.providers.base import ModelProvider, ModelResponse


class ScriptedProvider(ModelProvider):
    """Replays a fixed list of ModelResponse objects, one per call, in order."""

    def __init__(self, script: list[ModelResponse]) -> None:
        self._script = list(script)
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 32768,
        **kwargs: Any,
    ) -> ModelResponse:
        assert self.calls < len(self._script), "ScriptedProvider script exhausted — test drove more turns than scripted"
        response = self._script[self.calls]
        self.calls += 1
        return response


async def add_numbers(a: int, b: int) -> dict[str, Any]:
    if a == 999:
        raise ValueError("simulated failure for negative-path testing")
    return {"sum": a + b}


def _build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="add_numbers",
            description="Add two integers and return their sum. Use this whenever asked for a sum.",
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


def _tool_call_message(call_id: str, name: str, arguments_json: str) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": "\n\n",
        "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments_json}}],
    }


def _final_message(content: str) -> dict[str, Any]:
    return {"role": "assistant", "content": content, "tool_calls": None}


def _base_ctx(**overrides: Any) -> StageContext:
    messages = [
        {"role": "system", "content": "You are a calculator agent. Use the add_numbers tool."},
        {"role": "user", "content": "What is 17 + 25?"},
    ]
    defaults: dict[str, Any] = {"messages": messages, "tool_names": ["add_numbers"], "max_turns": 6}
    defaults.update(overrides)
    return StageContext(**defaults)


def test_happy_path_tool_call_then_final_answer() -> None:
    script = [
        ModelResponse(
            message=_tool_call_message("call_1", "add_numbers", json.dumps({"a": 17, "b": 25})),
            finish_reason="tool_calls",
            usage={},
        ),
        ModelResponse(message=_final_message("The answer is 42."), finish_reason="stop", usage={}),
    ]
    ctx = _base_ctx()

    result = asyncio.run(run_stage(ctx, ScriptedProvider(script), _build_registry()))

    assert result.ok is True
    assert "42" in result.content
    tool_messages = [m for m in ctx.messages if m.get("role") == "tool"]
    assert len(tool_messages) == 1
    assert json.loads(tool_messages[0]["content"])["sum"] == 42


def test_corrective_retry_on_malformed_tool_call_json() -> None:
    script = [
        ModelResponse(  # unquoted keys -> invalid JSON
            message=_tool_call_message("call_1", "add_numbers", "{a: 17, b: 25}"),
            finish_reason="tool_calls",
            usage={},
        ),
        ModelResponse(
            message=_tool_call_message("call_2", "add_numbers", json.dumps({"a": 17, "b": 25})),
            finish_reason="tool_calls",
            usage={},
        ),
        ModelResponse(message=_final_message("42"), finish_reason="stop", usage={}),
    ]
    ctx = _base_ctx()

    result = asyncio.run(run_stage(ctx, ScriptedProvider(script), _build_registry()))

    assert result.ok is True
    assert ctx.correction_count == 1
    tool_messages = [m for m in ctx.messages if m.get("role") == "tool"]
    # Both tool_call ids (the malformed one AND the corrected one) must have received a
    # matching tool-role response — an unresolved tool_call is invalid wire format for
    # a real OpenAI-compatible backend.
    by_id = {m["tool_call_id"]: json.loads(m["content"]) for m in tool_messages}
    assert by_id["call_1"]["ok"] is False
    assert by_id["call_2"]["sum"] == 42


def test_tool_exception_becomes_error_envelope_not_a_crash() -> None:
    script = [
        ModelResponse(
            message=_tool_call_message("call_1", "add_numbers", json.dumps({"a": 999, "b": 1})),
            finish_reason="tool_calls",
            usage={},
        ),
        ModelResponse(
            message=_final_message("The tool failed, but here is a fallback answer: 1000"),
            finish_reason="stop",
            usage={},
        ),
    ]
    ctx = _base_ctx()

    result = asyncio.run(run_stage(ctx, ScriptedProvider(script), _build_registry()))

    assert result.ok is True  # a tool handler exception must not crash the whole stage
    tool_messages = [m for m in ctx.messages if m.get("role") == "tool"]
    envelope = json.loads(tool_messages[0]["content"])
    assert envelope["ok"] is False
    assert envelope["error_type"] == "unknown"
