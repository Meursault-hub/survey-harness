"""Turns runs/{run_id}/eval_log.jsonl into the capability-gap numbers required by the
competition's deliverable #3, and runs/{run_id}/report.json into the output-quality
table. See 设计框架.md §9.1/§9.2.

Usage: python scripts/analyze_eval_log.py runs/<run_id>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize_process_reliability(records: list[dict]) -> dict:
    """§9.1: tool success rate by tool_name, invalid_arguments rate, retry convergence,
    thinking_mode token share, 429 hit count, prompt-cache A/B latency comparison."""
    raise NotImplementedError


def main() -> None:
    run_dir = Path(sys.argv[1])
    records = load_jsonl(run_dir / "eval_log.jsonl")
    print(json.dumps(summarize_process_reliability(records), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
