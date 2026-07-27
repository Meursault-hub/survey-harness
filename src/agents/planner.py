"""Stage 0-1: Task Intake + Planner. See 设计框架.md §3.2 (Stage 0/1), §3.5 (intake.json
schema, real retrieval topic), §3.4 (Plan-mode checkpoint).

Perspective discovery is STORM-inspired but grounded in Sciverse instead of Wikipedia:
mine section structures from existing high-citation survey/review papers on the topic
(§14.1).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from config.settings import load_scale_tier
from src.core.agent_loop import StageContext
from src.core.context_builder import build_messages, load_skill_body
from src.core.json_output import run_stage_expecting_json
from src.memory.outline_store import save_outline
from src.prompts.templates import planner_intake_task, planner_outline_task
from src.providers.base import ModelProvider
from src.providers.factory import get_default_provider
from src.tools.registry_factory import build_tool_registry

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "src" / "prompts"
SKILLS_DIR = REPO_ROOT / "skills"

# The project's real target survey topic (设计框架.md §3.5) — not an arbitrary demo
# placeholder. When raw_topic is empty, the pipeline should still produce the actual
# survey we're delivering, not a throwaway self-referential topic.
DEFAULT_DEMO_TOPIC = "World Models"

_VALID_SCALE_TIERS = ("comprehensive", "standard", "focused")
_INTAKE_REQUIRED_FIELDS = (
    "topic", "language", "time_range", "target_format", "scale_tier", "review_type",
    "must_cover", "avoid", "assumptions",
)
_OUTLINE_REQUIRED_FIELDS = ("topic", "perspectives", "sections")
_OUTLINE_SECTION_DEFAULTS = {
    "assigned_paper_ids": list,
    "figure_path": lambda: None,
    "revision_notes": list,
    "status": lambda: "planned",
    "needs_figure": lambda: False,
}


async def normalize_task_intake(
    raw_topic: str, overrides: dict[str, Any] | None = None, provider: ModelProvider | None = None
) -> dict[str, Any]:
    """Produces intake.json (§3.5). Falls back to the project's real target topic,
    "World Models" (DEFAULT_DEMO_TOPIC), if raw_topic is empty."""
    provider = provider or get_default_provider()
    system_prompt = (PROMPTS_DIR / "planner_intake_system.md").read_text(encoding="utf-8")
    task_message = planner_intake_task(raw_topic or DEFAULT_DEMO_TOPIC, overrides)
    messages = build_messages(system_prompt, skill_bodies=[], memory_context=[], task_message=task_message)

    ctx = StageContext(messages=messages, tool_names=[], max_turns=4)
    intake = await run_stage_expecting_json(ctx, provider, build_tool_registry([]), "intake.json")

    missing = [f for f in _INTAKE_REQUIRED_FIELDS if f not in intake]
    if missing:
        raise ValueError(f"intake.json missing required field(s): {missing}\n---\n{intake}")
    if intake["scale_tier"] not in _VALID_SCALE_TIERS:
        raise ValueError(f"intake.json scale_tier must be one of {_VALID_SCALE_TIERS}, got {intake['scale_tier']!r}")
    return intake


async def generate_outline(
    intake: dict[str, Any], run_dir: Path, provider: ModelProvider | None = None
) -> dict[str, Any]:
    """Produces outline.json (§5.2): perspectives, sections, key_questions per section,
    scaled to config/scale_tiers.yaml's target_sections for the active tier. Saves the
    result to run_dir via outline_store.save_outline before returning it."""
    provider = provider or get_default_provider()
    system_prompt = (PROMPTS_DIR / "planner_outline_system.md").read_text(encoding="utf-8")
    skill_body = load_skill_body(SKILLS_DIR / "survey-outline-design")
    tier_config = load_scale_tier(intake["scale_tier"])
    task_message = planner_outline_task(intake, tier_config)
    messages = build_messages(system_prompt, skill_bodies=[skill_body], memory_context=[], task_message=task_message)

    tool_names = ["search_literature", "get_citation_network"]
    ctx = StageContext(messages=messages, tool_names=tool_names, max_turns=20)
    outline = await run_stage_expecting_json(ctx, provider, build_tool_registry(tool_names), "outline.json")

    missing = [f for f in _OUTLINE_REQUIRED_FIELDS if f not in outline]
    if missing:
        raise ValueError(f"outline.json missing required field(s): {missing}\n---\n{outline}")

    # Planner only produces the structure/questions (survey-outline-design skill) —
    # assigned_paper_ids/figure_path/revision_notes are Corpus Builder/Illustrator's to
    # fill in later, but outline_store.save_outline validates their presence, so backfill
    # defaults here rather than loosen that validator for every other caller.
    for section in outline["sections"]:
        for field_name, default_factory in _OUTLINE_SECTION_DEFAULTS.items():
            section.setdefault(field_name, default_factory())

    save_outline(outline, run_dir)
    return outline
