#!/usr/bin/env bash
# Entry point for both the Live Demo and the Recorded Full Run (设计框架.md §3.6).
#
# Usage:
#   bash scripts/run_demo.sh --topic "..." [--tier comprehensive|standard|focused] [--auto-approve]
#
# Falls back to the project's real target topic, "World Models" (设计框架.md §3.5),
# when --topic is omitted, so the demo never stalls on "what topic do we use".
set -euo pipefail

cd "$(dirname "$0")/.."

TOPIC="${1:-World Models}"

echo "TODO(impl): python -m src.orchestrator --topic \"$TOPIC\" --run-dir runs/\$(date +demo)"
echo "See 设计框架.md §13 for build milestones; this script is a placeholder until"
echo "src/orchestrator.py:run_survey_pipeline is implemented."
