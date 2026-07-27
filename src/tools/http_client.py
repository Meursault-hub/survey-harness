"""Shared HTTP helper for every tool in this package. Every outbound network call in
src/tools/*.py must go through guarded_request() so the network allowlist
(src/sandbox/net_guard.py, config/tool_permissions.yaml) is enforced at one place, not
re-implemented per file. See 设计框架.md §7.2 and 代码构建计划.md Phase 3.

This is intentionally thin: it does the allowlist check and issues the request, but
leaves status-code interpretation (404 vs 429 vs 200) to each tool, since that meaning
is domain-specific (e.g. Sciverse's 404 on /content is an expected outcome, not a
failure — see skills/literature-search-playbook/SKILL.md).
"""
from __future__ import annotations

from typing import Any

import httpx

from config.settings import load_tool_permissions
from src.sandbox.net_guard import assert_host_allowed


def network_allowlist() -> list[str]:
    return load_tool_permissions()["network_allowlist"]


async def guarded_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> httpx.Response:
    """Raises NetworkPolicyError before ever opening a connection if `url`'s host is
    not on the allowlist. Network/timeout failures propagate as httpx exceptions —
    callers registered as tools rely on ToolRegistry.dispatch() (src/core/tool_registry.py)
    to turn those into the §4.2 error envelope; callers used directly from a dev script
    should catch them locally (see scripts/dev_phase3_run.py)."""
    assert_host_allowed(url, network_allowlist())
    async with httpx.AsyncClient(timeout=timeout) as client:
        return await client.request(method, url, headers=headers, params=params, json=json)
