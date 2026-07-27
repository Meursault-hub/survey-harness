"""First tests to write once fs_guard/net_guard are implemented — path escape and host
allowlist are the two things that must never regress silently (设计框架.md §7)."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.sandbox.fs_guard import PathEscapeError, resolve_workspace_path
from src.sandbox.net_guard import NetworkPolicyError, assert_host_allowed


def test_path_escape_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(PathEscapeError):
        resolve_workspace_path(tmp_path, "../../etc/passwd")


def test_disallowed_host_is_rejected() -> None:
    with pytest.raises(NetworkPolicyError):
        assert_host_allowed("https://evil.example.com/x", allowlist=["api.sciverse.space"])
