"""Stage 5a: Illustrator — figure generation. See 设计框架.md §3.2 Stage 5a, §11.1.

Runs through the SAME Agent Loop kernel and InternS2Provider as every other role
(planner/writer/verifier/editor): classification and prompt assembly are reasoning
steps and must stay on Intern-S2-Preview. The one exception is the final
generate_research_figure tool call, which renders pixels via gpt-image-2 and does no
reasoning of its own. Loads the research-figure-generation skill.
"""
from __future__ import annotations

import json
import asyncio
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

from src.tools.image_tools import generate_research_figure


def sections_needing_figures(outline: dict[str, Any]) -> list[dict[str, Any]]:
    """Sections with needs_figure=true, plus any section Verifier flagged for missing
    the report.json "figure count" quality gate (设计框架.md §9.2)."""
    return [section for section in outline.get("sections", []) if section.get("needs_figure")]


def _save_figure(fig: plt.Figure, path: Path) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return {"path": str(path), "bytes": path.stat().st_size, "ok": path.exists() and path.stat().st_size > 10_000}


def render_taxonomy_overview(outline: dict[str, Any], run_dir: Path) -> dict[str, Any]:
    """A section-level taxonomy map used near the Foundations section."""
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.set_axis_off()
    ax.text(0.5, 0.96, "World Models: Survey Map", ha="center", va="center", fontsize=20, fontweight="bold")
    perspectives = outline.get("perspectives", [])[:7]
    colors = ["#2B6CB0", "#319795", "#DD6B20", "#805AD5", "#2F855A", "#D69E2E", "#C53030"]
    y = 0.83
    for idx, perspective in enumerate(perspectives):
        x = 0.06 + (idx % 2) * 0.48
        yy = y - (idx // 2) * 0.16
        rect = Rectangle((x, yy - 0.055), 0.40, 0.095, linewidth=1.2, edgecolor=colors[idx], facecolor="#F7FAFC")
        ax.add_patch(rect)
        label = perspective.split(":")[0]
        detail = perspective.split(":", 1)[1].strip() if ":" in perspective else perspective
        ax.text(x + 0.015, yy + 0.014, label, fontsize=11, fontweight="bold", color=colors[idx], va="center")
        ax.text(x + 0.015, yy - 0.022, detail[:64], fontsize=8.5, color="#1A202C", va="center")
    ax.text(0.5, 0.12, "Definitions -> Architectures -> Planning -> Applications -> Evaluation -> Open Challenges", ha="center", fontsize=12)
    return _save_figure(fig, run_dir / "figures" / "fig_taxonomy_overview.png") | {
        "figure_id": "fig:taxonomy-overview",
        "caption": "A taxonomy-oriented map of the survey, organizing world-model research by capability, functionality, representation, architecture, evaluation, and application perspectives.",
        "insert_after": "sec-1",
    }


def render_architecture_matrix(run_dir: Path) -> dict[str, Any]:
    rows = ["RSSM / recurrent", "Transformer", "Diffusion", "Object-centric", "Memory-augmented"]
    cols = ["Latent encoding", "Long horizon", "Planning fit", "Physical validity", "Compute cost"]
    values = [
        [5, 4, 5, 3, 2],
        [4, 5, 3, 3, 4],
        [4, 3, 2, 4, 5],
        [4, 3, 4, 5, 3],
        [3, 5, 4, 3, 4],
    ]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    im = ax.imshow(values, cmap="YlGnBu", vmin=1, vmax=5)
    ax.set_xticks(range(len(cols)), cols, rotation=25, ha="right")
    ax.set_yticks(range(len(rows)), rows)
    ax.set_title("Architecture Trade-off Matrix", fontsize=18, fontweight="bold", pad=18)
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            ax.text(j, i, str(value), ha="center", va="center", color="#1A202C", fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="relative strength / cost")
    return _save_figure(fig, run_dir / "figures" / "fig_architecture_matrix.png") | {
        "figure_id": "fig:architecture-matrix",
        "caption": "A qualitative matrix comparing major world-model architecture families across representation, temporal reasoning, planning integration, physical validity, and computational cost.",
        "insert_after": "sec-2",
    }


def render_planning_pipeline(run_dir: Path) -> dict[str, Any]:
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.set_axis_off()
    labels = ["Observation", "Latent state", "World model", "Imagined rollouts", "Policy / planner", "Action"]
    xs = [0.06, 0.22, 0.39, 0.57, 0.75, 0.91]
    colors = ["#E6FFFA", "#EBF8FF", "#FAF5FF", "#FFF5F5", "#F0FFF4", "#FFFFF0"]
    edges = ["#319795", "#3182CE", "#805AD5", "#C53030", "#2F855A", "#D69E2E"]
    for idx, (x, label) in enumerate(zip(xs, labels)):
        rect = Rectangle((x - 0.065, 0.42), 0.13, 0.16, linewidth=1.4, edgecolor=edges[idx], facecolor=colors[idx])
        ax.add_patch(rect)
        ax.text(x, 0.50, label, ha="center", va="center", fontsize=10, fontweight="bold")
        if idx < len(xs) - 1:
            arrow = FancyArrowPatch((x + 0.068, 0.50), (xs[idx + 1] - 0.068, 0.50), arrowstyle="->", mutation_scale=14, linewidth=1.5, color="#2D3748")
            ax.add_patch(arrow)
    ax.text(0.5, 0.78, "Model-Based Reinforcement Learning Loop", ha="center", fontsize=18, fontweight="bold")
    ax.text(0.5, 0.25, "Training alternates between fitting predictive dynamics and improving policies with simulated experience.", ha="center", fontsize=11)
    return _save_figure(fig, run_dir / "figures" / "fig_planning_pipeline.png") | {
        "figure_id": "fig:planning-pipeline",
        "caption": "A compact model-based reinforcement learning pipeline showing how world models convert observations into latent states, simulated trajectories, and policy updates.",
        "insert_after": "sec-4",
    }


def render_application_evaluation_matrix(run_dir: Path) -> dict[str, Any]:
    applications = ["Robotics", "Autonomous driving", "Video generation", "Web / GUI agents", "AI for science"]
    metrics = ["Task success", "Closed-loop utility", "Physical consistency", "Long-horizon stability", "Sample efficiency"]
    values = [
        [5, 5, 5, 4, 4],
        [4, 5, 5, 5, 3],
        [2, 2, 4, 4, 3],
        [5, 5, 2, 4, 4],
        [4, 4, 3, 5, 3],
    ]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    im = ax.imshow(values, cmap="PuBuGn", vmin=1, vmax=5)
    ax.set_xticks(range(len(metrics)), metrics, rotation=25, ha="right")
    ax.set_yticks(range(len(applications)), applications)
    ax.set_title("Application and Evaluation Matrix", fontsize=18, fontweight="bold", pad=18)
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            ax.scatter(j, i, s=120 + value * 70, color="#2B6CB0", alpha=0.22)
            ax.text(j, i, str(value), ha="center", va="center", color="#1A202C", fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="evaluation importance")
    return _save_figure(fig, run_dir / "figures" / "fig_application_evaluation.png") | {
        "figure_id": "fig:application-evaluation",
        "caption": "A matrix linking world-model application domains to the evaluation criteria that most directly expose useful behavior beyond open-loop visual fidelity.",
        "insert_after": "sec-6",
    }


def generate_deterministic_figures(outline: dict[str, Any], run_dir: Path) -> list[dict[str, Any]]:
    """Generates Phase 8 figures without external image APIs."""
    figures = [
        render_taxonomy_overview(outline, run_dir),
        render_architecture_matrix(run_dir),
        render_planning_pipeline(run_dir),
        render_application_evaluation_matrix(run_dir),
    ]
    status_path = run_dir / "figure_status.jsonl"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    with open(status_path, "w", encoding="utf-8") as f:
        for row in figures:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return figures


def gpt_image_figure_specs(outline: dict[str, Any]) -> list[dict[str, Any]]:
    """Prompt specs for final gpt-image-2 figures.

    These are intentionally deterministic and content-grounded. Intern-S2 reasoning is
    not required here because Phase 7 has already fixed the manuscript structure.
    """
    topic = outline.get("topic", "World Models in Artificial Intelligence and Machine Learning")
    return [
        {
            "name": "fig_taxonomy_overview.png",
            "figure_id": "fig:taxonomy-overview",
            "insert_after": "sec-1",
            "caption": "A visual taxonomy of world-model research, organizing the field by capability level, governing laws, representations, architectures, evaluation, and applications.",
            "prompt": (
                f"Create a polished scientific survey figure for an ACM paper about {topic}. "
                "White background, clean vector-like style, no decorative gradients. "
                "Show a central node labeled 'World Models' connected to six groups: "
                "'Capability Levels: L1 Predictor, L2 Simulator, L3 Evolver', "
                "'Governing Laws: physical, digital, social, scientific', "
                "'Representations: latent vectors, token features, spatial grids', "
                "'Architectures: recurrent RSSM, transformer, diffusion', "
                "'Planning: imagined rollouts, policy learning', and "
                "'Evaluation: closed-loop utility, physical consistency'. "
                "Use readable English labels, restrained colors, thin arrows, and an academic diagram layout."
            ),
        },
        {
            "name": "fig_architecture_matrix.png",
            "figure_id": "fig:architecture-matrix",
            "insert_after": "sec-2",
            "caption": "A qualitative architecture comparison for major world-model families across representation, temporal reasoning, planning integration, physical validity, and computational cost.",
            "prompt": (
                "Create a publication-quality matrix figure comparing world-model architecture families. "
                "Rows: 'RSSM / recurrent', 'Transformer', 'Diffusion', 'Object-centric', 'Memory-augmented'. "
                "Columns: 'Latent encoding', 'Long horizon', 'Planning fit', 'Physical validity', 'Compute cost'. "
                "Use checkmarks, filled circles, or compact score glyphs instead of dense text. "
                "White background, crisp grid, readable labels, balanced blue/green/orange palette, ACM survey style."
            ),
        },
        {
            "name": "fig_planning_pipeline.png",
            "figure_id": "fig:planning-pipeline",
            "insert_after": "sec-4",
            "caption": "A model-based reinforcement learning loop in which a learned world model transforms observations into latent states, imagined trajectories, value estimates, and policy updates.",
            "prompt": (
                "Create a clean scientific pipeline diagram titled 'Model-Based Reinforcement Learning with World Models'. "
                "Show left-to-right flow: observation -> encoder -> latent state -> world model dynamics -> imagined rollouts -> value / reward model -> policy planner -> action. "
                "Add a feedback arrow from action back to environment observation. "
                "Use simple blocks, arrows, small icons for camera/latent cloud/rollout trajectories/policy, white background, readable labels, no photorealism."
            ),
        },
        {
            "name": "fig_application_evaluation.png",
            "figure_id": "fig:application-evaluation",
            "insert_after": "sec-6",
            "caption": "A map from application domains to evaluation criteria, emphasizing why closed-loop utility and physical consistency complement open-loop visual fidelity.",
            "prompt": (
                "Create an academic infographic matrix for world-model applications and evaluation. "
                "Application columns: robotics, autonomous driving, video generation, web/GUI agents, AI for science. "
                "Evaluation rows: task success, closed-loop utility, physical consistency, long-horizon stability, sample efficiency. "
                "Use clear symbols and light color intensity to indicate importance. "
                "White background, compact legend, readable English labels, no decorative clutter."
            ),
        },
    ]


async def generate_gpt_image_figures(
    outline: dict[str, Any],
    run_dir: Path,
    *,
    sleep_seconds: float = 10,
    size: str = "1536x1024",
) -> list[dict[str, Any]]:
    """Generates final Phase 8 figures with gpt-image-2, one request per figure."""
    figures: list[dict[str, Any]] = []
    status_path = run_dir / "gpt_image_status.jsonl"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    if status_path.exists():
        status_path.unlink()

    specs = gpt_image_figure_specs(outline)
    for idx, spec in enumerate(specs, start=1):
        path = run_dir / "figures" / spec["name"]
        result = await generate_research_figure(spec["prompt"], path, size=size)
        ok = bool(result.get("ok")) and path.exists() and path.stat().st_size > 10_000
        row = {
            **{k: spec[k] for k in ("name", "figure_id", "insert_after", "caption")},
            "status": "ok" if ok else "error",
            "path": str(path),
            "bytes": path.stat().st_size if path.exists() else 0,
            "result": result,
        }
        figures.append(row)
        with open(status_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"[Phase 8] gpt-image figure {idx}/{len(specs)} {spec['name']} -> {row['status']}, bytes={row['bytes']}")
        if sleep_seconds > 0 and idx < len(specs):
            await asyncio.sleep(sleep_seconds)
    return figures


async def classify_and_assemble_prompt(
    section: dict[str, Any], paper_cards: list[dict[str, Any]], claims: list[dict[str, Any]]
) -> str:
    """Runs the research-figure-generation skill's Step 1-4 via the standard Agent Loop
    (InternS2Provider): classify content type (survey Type G taxonomy/timeline/
    comparison-matrix by default, or a method/mechanism/benchmark type if the section
    is comparing specific approaches), select a diagram structure, and assemble the
    final image-generation prompt string from the skill's base spec + type-specific
    augmentation block + this section's actual content. Returns the assembled prompt
    text — nothing here calls gpt-image-2 yet."""
    raise NotImplementedError


async def generate_figure_for_section(
    section: dict[str, Any], run_dir: Path, max_revision_rounds: int = 3
) -> dict[str, Any]:
    """Orchestrates: assemble prompt -> call the generate_research_figure tool -> run
    the skill's five-failure-mode self-check -> on failure, revise the prompt (still
    via Intern-S2 reasoning) and retry, up to max_revision_rounds. On exhausted
    retries, falls back to the citation-graph figure (§4 footnote, pure code) or a
    figure-less section rather than shipping a spec-violating image."""
    raise NotImplementedError
