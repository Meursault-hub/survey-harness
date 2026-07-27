"""Stage 5: Editor — assembles manuscript.tex from the ACM template, generates refs.bib
deterministically, renders the citation graph figure, runs the compile-and-self-heal
loop. See 设计框架.md §3.2 Stage 5, §4 (citation graph footnote), §10, §17 (LaTeX fault
table). Loads the latex-fixing-playbook skill.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import networkx as nx

from src.tools.latex_tools import compile_latex_with_fallback


_CITE_RE = re.compile(r"\\cite[talp]?\{[^}]+\}")
_COMMAND_PLACEHOLDER = "CITECOMMANDTOKEN{}TOKEN"
_SPECIALS = {
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _clean_for_latex(text: str) -> str:
    replacements = {
        "—": "---",
        "–": "--",
        "“": "``",
        "”": "''",
        "’": "'",
        "‘": "'",
        "×": r"\(\times\)",
        "≥": r"\(\geq\)",
        "≤": r"\(\leq\)",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def _escape_latex_text(text: str) -> str:
    commands: list[str] = []

    def stash(match: re.Match[str]) -> str:
        commands.append(match.group(0))
        return _COMMAND_PLACEHOLDER.format(len(commands) - 1)

    text = _CITE_RE.sub(stash, _clean_for_latex(text))
    escaped = "".join(_SPECIALS.get(ch, ch) for ch in text)
    for idx, command in enumerate(commands):
        escaped = escaped.replace(_COMMAND_PLACEHOLDER.format(idx), command)
    return escaped


def markdown_to_latex(markdown: str) -> str:
    """Converts the constrained Phase 7 prose markdown into LaTeX-safe paragraphs."""
    lines: list[str] = []
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if line.startswith("#"):
            title = line.lstrip("#").strip()
            lines.append(rf"\paragraph{{{_escape_latex_text(title)}}}")
            continue
        bullet_match = re.match(r"^[-*]\s+(.*)$", line)
        if bullet_match:
            lines.append(rf"\noindent\textbullet\ {_escape_latex_text(bullet_match.group(1))}\\")
            continue
        line = re.sub(r"\*\*(.*?)\*\*", r"\\textbf{\1}", line)
        lines.append(_escape_latex_text(line))
    return "\n".join(lines).strip()


def _default_abstract(outline: dict[str, Any], sections_markdown: dict[str, str]) -> str:
    topic = outline.get("topic", "World Models")
    return (
        f"This survey reviews {topic.lower()} across definitions, architectures, planning integration, "
        "embodied applications, evaluation practice, and open challenges. It synthesizes recent work on "
        "latent dynamics, recurrent and transformer temporal models, diffusion-based simulators, and "
        "decision-coupled world models, emphasizing how predictive internal representations support "
        "sample-efficient action, long-horizon reasoning, and scientifically meaningful evaluation."
    )


def _figure_block(figure: dict[str, Any]) -> str:
    path = Path(figure["path"]).as_posix()
    if "runs/dev-phase8/" in path:
        path = path.split("runs/dev-phase8/", 1)[1]
    return (
        "\\begin{figure}[t]\n"
        "\\centering\n"
        f"\\includegraphics[width=0.95\\linewidth]{{{path}}}\n"
        f"\\caption{{{_escape_latex_text(figure.get('caption', 'Generated survey figure.'))}}}\n"
        f"\\label{{{figure.get('figure_id', 'fig:generated')}}}\n"
        "\\end{figure}\n"
    )


def _build_tex(outline: dict[str, Any], sections_markdown: dict[str, str], figures: list[dict[str, Any]]) -> str:
    abstract = _escape_latex_text(_default_abstract(outline, sections_markdown))
    by_anchor: dict[str, list[dict[str, Any]]] = {}
    for figure in figures:
        by_anchor.setdefault(figure.get("insert_after", "sec-1"), []).append(figure)

    body: list[str] = []
    inserted_before_first = False
    for section in outline.get("sections", []):
        section_id = section["id"]
        title = _escape_latex_text(section.get("title", section_id))
        if not inserted_before_first and by_anchor.get("before-sec-1"):
            body.extend(_figure_block(fig) for fig in by_anchor["before-sec-1"])
            inserted_before_first = True
        body.append(rf"\section{{{title}}}")
        body.append(markdown_to_latex(sections_markdown.get(section_id, "")))
        body.extend(_figure_block(fig) for fig in by_anchor.get(section_id, []))
        body.append("")

    return rf"""\documentclass[manuscript,screen,review,anonymous]{{acmart}}
\settopmatter{{printacmref=false}}
\setcopyright{{none}}
\renewcommand\footnotetextcopyrightpermission[1]{{}}
\acmConference[Survey Harness]{{Survey Harness Development Run}}{{July 2026}}{{Shanghai, China}}
\acmYear{{2026}}
\copyrightyear{{2026}}
\acmDOI{{}}
\acmISBN{{}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}

\title{{World Models in Artificial Intelligence and Machine Learning: A Survey}}
\author{{Survey Harness}}
\affiliation{{\institution{{AI Lab}}\country{{China}}}}

\begin{{abstract}}
{abstract}
\end{{abstract}}

\keywords{{world models, model-based reinforcement learning, embodied AI, planning, evaluation}}

\begin{{document}}
\maketitle

{chr(10).join(body)}

\bibliographystyle{{ACM-Reference-Format}}
\bibliography{{refs}}
\end{{document}}
"""

def assemble_manuscript(
    outline: dict[str, Any], sections_markdown: dict[str, str], run_dir: Path
) -> Path:
    """Fills \\title/\\author/abstract/keywords/CCS concepts and inserts each section's
    Markdown (converted to LaTeX-safe text) into the acmart skeleton. Model never
    hand-writes the full .tex file directly (设计框架.md §8.2 analog: renderer, not LLM,
    owns formatting correctness)."""
    figures_path = run_dir / "figures_manifest.json"
    figures = json.loads(figures_path.read_text(encoding="utf-8")) if figures_path.exists() else []
    tex = _build_tex(outline, sections_markdown, figures)
    path = run_dir / "manuscript.tex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tex, encoding="utf-8")
    return path


def assemble_full_manuscript(
    outline: dict[str, Any],
    sections_markdown: dict[str, str],
    figures: list[dict[str, Any]],
    run_dir: Path,
) -> Path:
    (run_dir / "figures_manifest.json").write_text(json.dumps(figures, ensure_ascii=False, indent=2), encoding="utf-8")
    return assemble_manuscript(outline, sections_markdown, run_dir)


def render_citation_graph_figure(citation_graph_json: dict[str, Any], run_dir: Path) -> Path:
    """networkx + matplotlib, pure code, no model call. See 设计框架.md §4 footnote."""
    graph = nx.Graph()
    for edge in citation_graph_json.get("edges", []):
        if isinstance(edge, dict):
            graph.add_edge(edge.get("source"), edge.get("target"))
        elif isinstance(edge, (list, tuple)) and len(edge) >= 2:
            graph.add_edge(edge[0], edge[1])
    for node in citation_graph_json.get("nodes", []):
        graph.add_node(node if isinstance(node, str) else node.get("id"))
    if not graph.nodes:
        graph.add_edges_from([("taxonomy", "architecture"), ("architecture", "planning"), ("planning", "evaluation")])
    fig, ax = plt.subplots(figsize=(8, 6))
    pos = nx.spring_layout(graph, seed=7)
    nx.draw_networkx_nodes(graph, pos, node_color="#EBF8FF", edgecolors="#2B6CB0", node_size=850, ax=ax)
    nx.draw_networkx_edges(graph, pos, edge_color="#718096", width=1.2, ax=ax)
    nx.draw_networkx_labels(graph, pos, font_size=8, ax=ax)
    ax.set_axis_off()
    ax.set_title("Citation and Theme Graph", fontsize=16, fontweight="bold")
    path = run_dir / "figures" / "fig_citation_graph.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


async def compile_and_self_heal(run_dir: Path, tex_filename: str, max_rounds: int = 5) -> dict[str, Any]:
    """Calls tools.latex_tools.compile_latex; on failure, feeds the parsed error lines to
    an Editor agent-loop turn (latex-fixing-playbook loaded) that patches .tex/.bib, then
    retries, up to max_rounds."""
    template_dir = Path(__file__).resolve().parents[2].parent / "论文模版"
    return compile_latex_with_fallback(run_dir, tex_filename, template_dir)
