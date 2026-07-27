"""Tool registration/dispatch + the unified error envelope and truncation wrapper.
See 设计框架.md §4.2.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Callable, Protocol


class ToolHandler(Protocol):
    async def __call__(self, **kwargs: Any) -> dict[str, Any]: ...


@dataclass
class ToolSpec:
    name: str
    description: str          # WHAT+WHEN+LIMITS three-part template, see §2.3
    parameters_schema: dict[str, Any]
    handler: ToolHandler
    timeout_seconds: float
    max_retries: int = 0


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def schemas(self, names: list[str]) -> list[dict[str, Any]]:
        """OpenAI-shaped `tools=[...]` payload for the given subset (§3.2: each role only
        sees the tools it needs)."""
        schemas: list[dict[str, Any]] = []
        for name in names:
            spec = self._tools.get(name)
            if spec is None:
                raise KeyError(f"tool {name!r} was requested but never registered")
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": spec.parameters_schema,
                    },
                }
            )
        return schemas

    async def dispatch(
        self, name: str, args: dict[str, Any], permissions: dict[str, Any]
    ) -> dict[str, Any]:
        """Runs sandbox checks (permissions), then the tool's handler with its own
        timeout/retry policy. Never raises — always returns the §4.2 error envelope on
        failure."""
        spec = self._tools.get(name)
        if spec is None:
            return error_envelope("invalid_args", f"unknown tool {name!r}", retriable=False)

        # Phase 1 placeholder: always allow. Phase 12 replaces this call with real
        # fs_guard/net_guard/proc_guard enforcement driven by `permissions` (the
        # per-tool block from config/tool_permissions.yaml) without changing this
        # call site or dispatch()'s return contract.
        permission_error = _check_permissions(spec, args, permissions)
        if permission_error is not None:
            return permission_error

        attempts = spec.max_retries + 1
        last_error: dict[str, Any] = error_envelope("unknown", f"{name} produced no result", retriable=True)
        for attempt in range(attempts):
            try:
                return await asyncio.wait_for(spec.handler(**args), timeout=spec.timeout_seconds)
            except asyncio.TimeoutError:
                last_error = error_envelope(
                    "timeout", f"{name} timed out after {spec.timeout_seconds}s", retriable=True
                )
            except TypeError as e:
                # A bad-signature call (missing/extra args) will never succeed on retry.
                return error_envelope("invalid_args", f"{name} received bad arguments: {e}", retriable=False)
            except Exception as e:  # noqa: BLE001 - tool handlers are untrusted, must never crash the loop
                last_error = error_envelope("unknown", f"{name} raised {e!r}", retriable=True)
            if attempt < attempts - 1:
                await asyncio.sleep(min(2**attempt, 5))
        return last_error


def _check_permissions(
    spec: ToolSpec, args: dict[str, Any], permissions: dict[str, Any]
) -> dict[str, Any] | None:
    """Returns None when the call is allowed, or an error envelope when it is not.
    Phase 1: always allow (no sandbox wired up yet). Phase 12 fills this in with real
    fs_guard.resolve_workspace_path / net_guard.assert_host_allowed / proc_guard
    checks against `permissions` (see config/tool_permissions.yaml)."""
    return None


def safe_tool_result(result: dict[str, Any], limit_chars: int = 6000) -> str:
    """§4.2: truncate long tool results, point to the on-disk raw copy instead of
    dropping data."""
    text = json.dumps(result, ensure_ascii=False)
    if len(text) <= limit_chars:
        return text
    raw_path = result.get("_raw_path", "runs/<run_id>/raw/")
    remaining = len(text) - limit_chars
    return (
        text[:limit_chars]
        + f"...[truncated, {remaining} more chars, full result saved to {raw_path}, "
        f"use an offset to continue reading]"
    )


def error_envelope(
    error_type: str, message: str, retriable: bool
) -> dict[str, Any]:
    """§4.2 unified error shape. error_type in: timeout | network | not_found |
    invalid_args | rate_limited | permission_denied | unknown."""
    return {"ok": False, "error_type": error_type, "message": message, "retriable": retriable}
