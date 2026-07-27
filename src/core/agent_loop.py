"""The Agent Loop kernel — model-agnostic, task-agnostic. See 设计框架.md §2.2 for the
full state machine this implements: validate/retry tool_calls, loop-detection, length
continuation, max_turns cutoff.

This file owns none of the survey-specific logic (that lives in src/agents/*); it only
knows "messages in, messages out, call a tool or don't".
"""
from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from src.core.tool_registry import ToolRegistry, error_envelope, safe_tool_result
from src.providers.base import ModelProvider


@dataclass
class StageContext:
    """Everything one Agent Loop invocation needs: assembled messages, tool subset,
    permission scope, and turn budget. Built by context_builder.py per pipeline stage."""

    messages: list[dict[str, Any]]
    tool_names: list[str]
    max_turns: int = 25
    permissions: dict[str, Any] = field(default_factory=dict)
    correction_count: int = 0


@dataclass
class StageResult:
    ok: bool
    content: str | None = None
    reason: str | None = None


MAX_CORRECTIVE_RETRIES = 3
LOOP_DETECTION_REPEAT_THRESHOLD = 2  # same call signature seen this many times -> abort


def _assistant_message_for_history(message: dict[str, Any]) -> dict[str, Any]:
    """Only role/content/tool_calls travel forward into the next turn's messages list.
    `reasoning_content` (often hundreds of tokens per turn — see LESSONS.md Phase 0
    item 3) must NOT be replayed back to the model on every subsequent turn, or a
    multi-turn tool loop's context would grow purely from restated chain-of-thought
    that the model never needs to re-read."""
    trimmed: dict[str, Any] = {"role": message.get("role", "assistant"), "content": message.get("content")}
    if message.get("tool_calls"):
        trimmed["tool_calls"] = message["tool_calls"]
    return trimmed


def _call_signature(calls: list[dict[str, Any]]) -> str:
    return json.dumps(
        sorted((c["name"], json.dumps(c["arguments"], sort_keys=True)) for c in calls),
        ensure_ascii=False,
    )


async def run_stage(
    ctx: StageContext,
    provider: ModelProvider,
    tools: ToolRegistry,
) -> StageResult:
    """§2.2 state machine. Raises nothing to the caller — all failure modes resolve into
    a StageResult so the Orchestrator never has to catch model/tool exceptions directly."""
    recent_calls: deque[str] = deque(maxlen=6)
    tool_schemas = tools.schemas(ctx.tool_names)

    for _turn in range(ctx.max_turns):
        response = await provider.chat(messages=ctx.messages, tools=tool_schemas)
        message = response.message
        ctx.messages.append(_assistant_message_for_history(message))

        if response.finish_reason == "length":
            # LESSONS.md Phase 0 item 3: thinking_mode can exhaust max_tokens before the
            # visible answer finishes. Ask the model to pick up where it left off rather
            # than silently accepting a truncated `content`.
            ctx.messages.append(
                {"role": "user", "content": "[CONTINUE] Your previous response was cut off. Continue exactly where you left off."}
            )
            continue

        calls, parse_error = safe_parse_tool_calls(message)

        if parse_error is not None:
            ctx.correction_count += 1
            if ctx.correction_count > MAX_CORRECTIVE_RETRIES:
                return StageResult(ok=False, reason=f"repeated_invalid_tool_calls: {parse_error}")
            # Every tool_call id the model emitted must get a matching tool-role
            # response, or a strict OpenAI-compatible backend will reject the *next*
            # request (an unresolved tool_call is invalid wire format) — so the
            # correction travels as a per-call tool-role error envelope, not a bare
            # user-role nudge that would leave those ids dangling.
            for raw_call in message.get("tool_calls") or []:
                function = raw_call.get("function") or {}
                ctx.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": raw_call.get("id"),
                        "name": function.get("name", "unknown"),
                        "content": safe_tool_result(
                            error_envelope(
                                "invalid_args",
                                f"Could not parse this tool call's arguments: {parse_error}",
                                retriable=True,
                            )
                        ),
                    }
                )
            ctx.messages.append(
                {
                    "role": "user",
                    "content": (
                        "One or more tool calls above had invalid JSON arguments (see the "
                        "tool error messages). Re-emit corrected tool call(s) with valid JSON."
                    ),
                }
            )
            continue

        if not calls:
            return StageResult(ok=True, content=extract_answer(message))

        signature = _call_signature(calls)
        if recent_calls.count(signature) >= LOOP_DETECTION_REPEAT_THRESHOLD:
            return StageResult(ok=False, reason=f"tool_call_loop_detected: {signature}")
        recent_calls.append(signature)

        for call in calls:
            result = await tools.dispatch(call["name"], call["arguments"], ctx.permissions)
            ctx.messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": call["name"],
                    "content": safe_tool_result(result),
                }
            )

    return StageResult(ok=False, reason="max_turns_exceeded")


def safe_parse_tool_calls(message: dict[str, Any]) -> tuple[list[dict[str, Any]] | None, str | None]:
    """Returns (calls, None) on success — `calls` is `[]` when the model made no tool
    call at all — or (None, error_message) as soon as any one tool_call has malformed
    JSON arguments. §2.2 / §8: this is where Intern-S2's known tool-calling instability
    gets caught before it ever reaches a tool handler."""
    raw_calls = message.get("tool_calls") or []
    if not raw_calls:
        return [], None

    parsed: list[dict[str, Any]] = []
    for raw_call in raw_calls:
        function = raw_call.get("function") or {}
        name = function.get("name")
        if not name:
            return None, f"tool_call {raw_call.get('id')!r} is missing a function name"
        raw_arguments = function.get("arguments", "") or "{}"
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError as e:
            return None, f"tool_call {raw_call.get('id')!r} for {name!r} has invalid JSON arguments ({raw_arguments!r}): {e}"
        parsed.append({"id": raw_call.get("id"), "name": name, "arguments": arguments})
    return parsed, None


def extract_answer(message: dict[str, Any]) -> str:
    """Defensive CoT extraction. LESSONS.md Phase 0 item 2 confirmed empirically that
    Intern-S2's CoT lands in `message.reasoning_content`, and `content` already holds
    only the final answer — so the common case is a plain strip(). The <think> tag
    branch is a defensive fallback for a future account/model where CoT rides inside
    `content` instead (not observed so far, cheap to guard against)."""
    content = message.get("content") or ""
    if isinstance(content, str) and "<think>" in content and "</think>" in content:
        content = content.split("</think>", 1)[1]
    return content.strip()
