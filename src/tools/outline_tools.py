"""Structured outline.json mutation tool (update_outline) — safer than letting the model
free-write the file, enforces the schema in 设计框架.md §5.2."""
from __future__ import annotations

from typing import Any


async def update_outline(run_id: str, section_id: str, patch: dict[str, Any]) -> dict:
    """Validates `patch` against the outline.json section schema before writing."""
    raise NotImplementedError
