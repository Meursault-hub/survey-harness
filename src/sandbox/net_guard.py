"""Network host allowlist. See 设计框架.md §7.2 — default deny + exact hostname match,
no wildcards. Every outbound HTTP call in src/tools/* must go through this wrapper.
"""
from __future__ import annotations

from urllib.parse import urlparse


class NetworkPolicyError(Exception):
    pass


def assert_host_allowed(url: str, allowlist: list[str]) -> None:
    host = urlparse(url).hostname or ""
    if host not in allowlist:
        raise NetworkPolicyError(f"host {host!r} is not in the network allowlist")
