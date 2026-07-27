"""Path allowlist enforcement. See 设计框架.md §7.1 — every file tool must resolve its
path through here before touching disk: reject `..`, absolute paths, and symlink escapes
outside runs/{run_id}/.
"""
from __future__ import annotations

from pathlib import Path


class PathEscapeError(Exception):
    pass


def resolve_workspace_path(run_dir: Path, relative_path: str) -> Path:
    """Raises PathEscapeError if the resolved path is not inside run_dir."""
    candidate = (run_dir / relative_path).resolve()
    run_dir_resolved = run_dir.resolve()
    if run_dir_resolved not in candidate.parents and candidate != run_dir_resolved:
        raise PathEscapeError(f"{relative_path} escapes workspace root {run_dir}")
    return candidate
