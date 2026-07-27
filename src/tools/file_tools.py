"""Generic workspace file read/write, gated by src/sandbox/fs_guard.py. See 设计框架.md
§4.1 and §7.1 — every path must resolve inside runs/{run_id}/ before touching disk."""
from __future__ import annotations


async def read_workspace_file(path: str, offset: int = 0, limit_lines: int = 2000) -> dict:
    raise NotImplementedError


async def write_workspace_file(path: str, content: str) -> dict:
    """Max 2MB per write (config/tool_permissions.yaml:filesystem.max_write_bytes)."""
    raise NotImplementedError
