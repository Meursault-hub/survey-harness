"""Restricted subprocess execution — only pdflatex/bibtex/xelatex may ever be invoked by
a tool, each with a timeout and cwd pinned to the run's workspace. See 设计框架.md §7.3.
"""
from __future__ import annotations

from pathlib import Path

ALLOWED_EXECUTABLES = {"pdflatex", "bibtex", "xelatex"}


class SubprocessPolicyError(Exception):
    pass


def assert_executable_allowed(executable: str) -> None:
    if executable not in ALLOWED_EXECUTABLES:
        raise SubprocessPolicyError(f"{executable!r} is not on the sandbox allowlist")


def run_restricted(executable: str, args: list[str], cwd: Path, env: dict, timeout_seconds: float):
    assert_executable_allowed(executable)
    raise NotImplementedError("subprocess.run([executable, *args], cwd=cwd, env=env, timeout=timeout_seconds)")
