"""Helpers for stages whose expected output is JSON. Wraps run_stage
with a robust extractor and a corrective retry loop, mirroring agent_loop.py's
tool-call corrective-retry pattern — same problem (Intern-S2-Preview does not reliably
follow constitution.md's "JSON only, no prose, no fences" instruction), same fix shape
(retry in-conversation rather than fail the whole stage on the first bad turn). See
LESSONS.md Phase 4 for the empirical case that motivated this (prose-prefixed,
markdown-fenced, and truncated JSON all observed in real Planner outline generation).
"""
from __future__ import annotations

import json
import re
from typing import Any

from src.core.agent_loop import StageContext, run_stage
from src.core.tool_registry import ToolRegistry
from src.providers.base import ModelProvider

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _candidate_json_strings(text: str, open_char: str, close_char: str) -> list[str]:
    candidates = [text.strip()]
    fence_match = _FENCE_RE.search(text)
    if fence_match:
        candidates.append(fence_match.group(1).strip())
    first = text.find(open_char)
    last = text.rfind(close_char)
    if first != -1 and last > first:
        candidates.append(text[first : last + 1])
    return candidates


def extract_json_object(text: str, label: str) -> dict[str, Any]:
    """Tries, in order: (1) the whole trimmed text, (2) the first ```-fenced block,
    (3) the substring between the first '{' and the last '}'. Raises ValueError
    (with the original text, truncated, attached) if none of these parse — the caller
    decides whether that's worth a corrective retry."""
    candidates = _candidate_json_strings(text, "{", "}")

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    raise ValueError(f"{label}: could not extract a valid JSON object from model output:\n---\n{text[:2000]}")


def extract_json_array(text: str, label: str) -> list[Any]:
    """Same extraction strategy as extract_json_object(), but for a top-level JSON
    array. Phase 5 batch scoring needs this because the Corpus Builder must return one
    entry per candidate paper, not wrap the output in an arbitrary object."""
    candidates = _candidate_json_strings(text, "[", "]")

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            continue
    raise ValueError(f"{label}: could not extract a valid JSON array from model output:\n---\n{text[:2000]}")


async def run_stage_expecting_json(
    ctx: StageContext,
    provider: ModelProvider,
    tools: ToolRegistry,
    label: str,
    max_correction_rounds: int = 2,
) -> dict[str, Any]:
    """Calls run_stage; on a non-ok result or an unparseable/truncated JSON answer,
    appends a corrective user message to ctx.messages and retries (reusing the same
    growing conversation, so the model sees its own previous attempt) up to
    max_correction_rounds times before raising."""
    last_error = ""
    for attempt in range(max_correction_rounds + 1):
        result = await run_stage(ctx, provider, tools)
        if not result.ok:
            last_error = f"stage did not complete: {result.reason}"
            if attempt >= max_correction_rounds:
                break
            ctx.messages.append(
                {
                    "role": "user",
                    "content": f"Your previous attempt did not complete ({result.reason}). Please retry.",
                }
            )
            continue
        try:
            return extract_json_object(result.content, label)
        except ValueError as e:
            last_error = str(e)
            if attempt >= max_correction_rounds:
                break
            ctx.messages.append(
                {
                    "role": "user",
                    "content": (
                        f"{label}: your previous response was not a single valid JSON object — it may "
                        "have included prose before/after it, markdown code fences, or been cut off "
                        "before the closing brace. Re-emit ONLY the complete JSON object now: no prose, "
                        "no markdown fences, nothing after the final closing brace."
                    ),
                }
            )
    raise RuntimeError(f"{label}: failed after {max_correction_rounds + 1} attempt(s): {last_error}")


async def run_stage_expecting_json_array(
    ctx: StageContext,
    provider: ModelProvider,
    tools: ToolRegistry,
    label: str,
    max_correction_rounds: int = 2,
) -> list[Any]:
    """Array-shaped sibling of run_stage_expecting_json(). Keeps the same corrective
    retry behavior so batch-scoring stages do not grow one-off JSON parsing code."""
    last_error = ""
    for attempt in range(max_correction_rounds + 1):
        result = await run_stage(ctx, provider, tools)
        if not result.ok:
            last_error = f"stage did not complete: {result.reason}"
            if attempt >= max_correction_rounds:
                break
            ctx.messages.append(
                {
                    "role": "user",
                    "content": f"Your previous attempt did not complete ({result.reason}). Please retry.",
                }
            )
            continue
        try:
            return extract_json_array(result.content, label)
        except ValueError as e:
            last_error = str(e)
            if attempt >= max_correction_rounds:
                break
            ctx.messages.append(
                {
                    "role": "user",
                    "content": (
                        f"{label}: your previous response was not a single valid JSON array — it may "
                        "have included prose before/after it, markdown code fences, or been cut off "
                        "before the closing bracket. Re-emit ONLY the complete JSON array now: no prose, "
                        "no markdown fences, nothing after the final closing bracket."
                    ),
                }
            )
    raise RuntimeError(f"{label}: failed after {max_correction_rounds + 1} attempt(s): {last_error}")
