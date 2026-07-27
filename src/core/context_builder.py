"""Assembles the messages list for a given pipeline stage: fixed prefix (system prompt +
loaded skill body + tool schemas) followed by volatile suffix (retrieved evidence, prior
tool results). Keeping this split append-only is what makes the §2.4 prompt-cache
experiment meaningful — do not reorder or edit earlier messages once appended.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

# src/prompts/constitution.md is the single source of truth for the constitution text
# (this module used to also carry a hardcoded copy — removed, see LESSONS.md Phase 1:
# a second copy could silently drift from the file every prompt-design edit touches).
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_constitution() -> str:
    return (PROMPTS_DIR / "constitution.md").read_text(encoding="utf-8").strip()


def load_skill_body(skill_dir: Path) -> str:
    """Reads SKILL.md, strips the YAML frontmatter, returns the L2 body text (§6.1)."""
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    if text.startswith("---"):
        closing = text.find("\n---", 3)
        if closing != -1:
            body_start = text.find("\n", closing + 4)
            text = text[body_start + 1 :] if body_start != -1 else ""
    return text.strip()


def build_messages(
    role_system_prompt: str,
    skill_bodies: list[str],
    memory_context: list[dict[str, Any]],
    task_message: str,
) -> list[dict[str, Any]]:
    """Fixed prefix = constitution.md + role_system_prompt + skill_bodies, concatenated
    into a SINGLE `system`-role message. This used to be one message per part (an
    independent prefix boundary per §2.4/§2.5's prompt-cache reasoning) — changed in
    Phase 4 after an empirical finding: Intern-S2-Preview's hosted API returns
    finish_reason="error" (content: "in prompt processing error") when given more than
    one system-role message. See LESSONS.md Phase 4. The parts are still joined in the
    same fixed order and stay unchanging across a stage's turns, so the intent (a
    stable prefix ahead of the volatile suffix) is preserved even though the physical
    message count is not. Volatile suffix = memory_context (already-built message
    dicts) + task_message as the final `user` message."""
    prefix_parts = [load_constitution(), role_system_prompt.strip(), *(body.strip() for body in skill_bodies)]
    messages: list[dict[str, Any]] = [{"role": "system", "content": "\n\n---\n\n".join(prefix_parts)}]
    messages.extend(memory_context)
    messages.append({"role": "user", "content": task_message})
    return messages
