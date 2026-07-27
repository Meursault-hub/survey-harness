"""Environment-driven settings. See 设计框架.md §11 (provider switching) and §18 (scale tiers).

Nothing in this module may hard-code a key, host, or path — every value here is either an
env var default or a loader for the YAML config files in this directory.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

CONFIG_DIR = Path(__file__).parent
REPO_ROOT = CONFIG_DIR.parent

# Loads survey-harness/.env into os.environ on first import of this module (idempotent,
# never overrides a variable the shell/CI already set). Every *Settings.from_env()
# below reads plain os.environ — this is the one place that makes .env actually take
# effect, regardless of whether the process was launched via run_demo.sh, pytest, or a
# notebook. See ../.env (real keys, gitignored) — there is no .env.example; .env itself
# is the template (see chat history for why).
load_dotenv(REPO_ROOT / ".env")


@dataclass(frozen=True)
class InternS2Settings:
    api_key: str
    base_url: str
    model: str

    @classmethod
    def from_env(cls) -> "InternS2Settings":
        return cls(
            api_key=os.environ["INTERN_API_KEY"],
            base_url=os.environ.get("INTERN_BASE_URL", "https://chat.intern-ai.org.cn/api/v1/"),
            model=os.environ.get("INTERN_MODEL", "intern-s2-preview"),
        )


@dataclass(frozen=True)
class GptImageSettings:
    """gpt-image-2, accessed as a tool (generate_research_figure), never as a
    ModelProvider — see 设计框架.md §11.1. Image rendering only; all reasoning/text
    generation stays on Intern-S2-Preview."""

    api_key: str
    base_url: str
    model: str

    @classmethod
    def from_env(cls) -> "GptImageSettings":
        return cls(
            api_key=os.environ["GPT_IMAGE_API_KEY"],
            base_url=os.environ.get("GPT_IMAGE_BASE_URL", "https://www.packyapi.com"),
            model=os.environ.get("GPT_IMAGE_MODEL", "gpt-image-2"),
        )


@dataclass(frozen=True)
class HarnessSettings:
    model_provider: str
    scale_tier: str
    sciverse_token: str
    mineru_token: str
    enable_web_fallback: bool
    acm_template_dir: Path

    @classmethod
    def from_env(cls) -> "HarnessSettings":
        return cls(
            model_provider=os.environ.get("MODEL_PROVIDER", "intern_s2"),
            scale_tier=os.environ.get("SURVEY_SCALE_TIER", "comprehensive"),
            sciverse_token=os.environ.get("SCIVERSE_API_TOKEN", ""),
            mineru_token=os.environ.get("MINERU_TOKEN", ""),
            enable_web_fallback=os.environ.get("ENABLE_WEB_FALLBACK", "true").lower() == "true",
            acm_template_dir=Path(
                os.environ.get("ACM_TEMPLATE_DIR", str(REPO_ROOT.parent / "论文模版"))
            ),
        )


def load_scale_tier(tier_name: str | None = None) -> dict:
    """Load one tier block from scale_tiers.yaml (§18 / §19)."""
    import yaml

    with open(CONFIG_DIR / "scale_tiers.yaml", encoding="utf-8") as f:
        tiers = yaml.safe_load(f)
    return tiers[tier_name or HarnessSettings.from_env().scale_tier]


def load_tool_permissions() -> dict:
    """Load tool_permissions.yaml (§4, §7)."""
    import yaml

    with open(CONFIG_DIR / "tool_permissions.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
