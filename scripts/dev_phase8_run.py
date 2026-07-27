"""Phase 8 dev artifact generator — figures, BibTeX, LaTeX manuscript, and PDF.

Run with:
  C:/Users/lenovo/.conda/envs/ailab/python.exe -u scripts/dev_phase8_run.py

This script is deterministic by default: it uses matplotlib figures rather than
calling image APIs, then compiles an ACM-style manuscript from Phase 7 drafts.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from pathlib import Path
from typing import Any

from config.settings import HarnessSettings
from src.agents.editor import assemble_full_manuscript
from src.agents.illustrator import generate_deterministic_figures, generate_gpt_image_figures
from src.agents.writer import extract_used_bibkeys
from src.memory.state_log import append_state
from src.tools.bibtex_tools import generate_bibtex_file
from src.tools.latex_tools import compile_latex_with_fallback

REPO_ROOT = Path(__file__).resolve().parents[1]
PHASE4_DIR = REPO_ROOT / "runs" / "dev-phase4"
PHASE5_DIR = REPO_ROOT / "runs" / "dev-phase5"
PHASE7_DIR = REPO_ROOT / "runs" / "dev-phase7"
OUT_DIR = REPO_ROOT / "runs" / "dev-phase8"

checks: dict[str, Any] = {}


def log(name: str, ok: bool, detail: str = "") -> None:
    checks[name] = {"ok": ok, "detail": detail}
    print(f"[Phase 8] {name} -> {'ok' if ok else 'fail'}{', ' + detail if detail else ''}")


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def load_sections(outline: dict[str, Any]) -> dict[str, str]:
    sections: dict[str, str] = {}
    for section in outline.get("sections", []):
        section_id = section["id"]
        path = PHASE7_DIR / "draft_sections" / f"{section_id}.md"
        if path.exists():
            sections[section_id] = path.read_text(encoding="utf-8")
    return sections


def collect_used_citations(sections_markdown: dict[str, str]) -> list[str]:
    used: list[str] = []
    for text in sections_markdown.values():
        for key in extract_used_bibkeys(text):
            if key not in used:
                used.append(key)
    return used


def write_refs_bib(selected: list[dict[str, Any]], used_bibkeys: list[str], out_dir: Path) -> Path:
    selected_by_key = {paper.get("bibkey"): paper for paper in selected if paper.get("bibkey")}
    missing = [key for key in used_bibkeys if key not in selected_by_key]
    entries = [selected_by_key[key] for key in used_bibkeys if key in selected_by_key]
    entries.extend(paper for paper in selected if paper.get("bibkey") not in set(used_bibkeys))
    bibtex = generate_bibtex_file(entries)
    path = out_dir / "refs.bib"
    path.write_text(bibtex, encoding="utf-8")
    save_json(out_dir / "citation_validation.json", {"used_bibkeys": used_bibkeys, "missing_from_selected": missing})
    return path


def validate_phase8(out_dir: Path, figures: list[dict[str, Any]], used_bibkeys: list[str], compile_result: dict[str, Any]) -> dict[str, Any]:
    tex_path = out_dir / "manuscript.tex"
    bib_path = out_dir / "refs.bib"
    pdf_path = out_dir / "manuscript.pdf"
    bib_text = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    tex_text = tex_path.read_text(encoding="utf-8") if tex_path.exists() else ""
    unresolved_log = bool(compile_result.get("undefined_citations"))
    missing_citations = [key for key in used_bibkeys if f"{{{key}," not in bib_text]
    referenced_figures = re.findall(r"\\includegraphics\[.*?\]\{([^}]+)\}", tex_text)
    missing_figures = [fig for fig in referenced_figures if not (out_dir / fig).exists()]
    return {
        "tex_exists": tex_path.exists(),
        "bib_exists": bib_path.exists(),
        "pdf_exists": pdf_path.exists(),
        "pdf_bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
        "figure_count": len(figures),
        "valid_figure_count": sum(1 for fig in figures if Path(fig["path"]).exists() and Path(fig["path"]).stat().st_size > 10_000),
        "used_citation_count": len(used_bibkeys),
        "missing_citations": missing_citations,
        "missing_figures": missing_figures,
        "undefined_citations": compile_result.get("undefined_citations", []),
        "compile_success": bool(compile_result.get("success")),
        "success": (
            tex_path.exists()
            and bib_path.exists()
            and pdf_path.exists()
            and pdf_path.stat().st_size > 20_000
            and len(figures) >= 2
            and not missing_citations
            and not missing_figures
            and not unresolved_log
            and bool(compile_result.get("success"))
        ),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-compile", action="store_true")
    parser.add_argument("--figure-mode", choices=["deterministic", "gpt-image", "auto"], default="deterministic")
    parser.add_argument("--image-sleep-seconds", type=float, default=10)
    parser.add_argument("--image-size", default="1536x1024")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outline = json.loads((PHASE4_DIR / "outline.json").read_text(encoding="utf-8"))
    selected = load_jsonl(PHASE5_DIR / "selected_papers.jsonl")
    sections_markdown = load_sections(outline)
    log("load_inputs", bool(outline.get("sections")) and bool(selected) and bool(sections_markdown), f"sections={len(sections_markdown)}, selected={len(selected)}")

    if args.figure_mode in {"gpt-image", "auto"}:
        figures = await generate_gpt_image_figures(
            outline,
            OUT_DIR,
            sleep_seconds=args.image_sleep_seconds,
            size=args.image_size,
        )
        if args.figure_mode == "auto" and (len(figures) < 2 or any(not fig.get("bytes") for fig in figures)):
            print("[Phase 8] gpt-image path incomplete; falling back to deterministic figures")
            figures = generate_deterministic_figures(outline, OUT_DIR)
    else:
        figures = generate_deterministic_figures(outline, OUT_DIR)
    save_json(OUT_DIR / "figures_manifest.json", figures)
    figures_ok = len(figures) >= 2 and all(
        (fig.get("ok") is True) or (fig.get("status") == "ok") for fig in figures
    )
    log("generate_figures", figures_ok, f"mode={args.figure_mode}, figures={len(figures)}")

    used_bibkeys = collect_used_citations(sections_markdown)
    refs_path = write_refs_bib(selected, used_bibkeys, OUT_DIR)
    log("write_refs_bib", refs_path.exists() and refs_path.stat().st_size > 1000, f"used_citations={len(used_bibkeys)}")

    tex_path = assemble_full_manuscript(outline, sections_markdown, figures, OUT_DIR)
    log("assemble_manuscript", tex_path.exists() and tex_path.stat().st_size > 5000, f"bytes={tex_path.stat().st_size if tex_path.exists() else 0}")

    if args.skip_compile:
        compile_result = {"success": False, "skipped": True, "undefined_citations": []}
    else:
        settings = HarnessSettings.from_env()
        compile_result = compile_latex_with_fallback(OUT_DIR, "manuscript.tex", settings.acm_template_dir)
    save_json(OUT_DIR / "compile_log_summary.json", compile_result)
    log("compile_latex", bool(compile_result.get("success")), f"engine={compile_result.get('engine')}, pdf_bytes={compile_result.get('pdf_bytes')}")

    validation = validate_phase8(OUT_DIR, figures, used_bibkeys, compile_result)
    save_json(OUT_DIR / "phase8_validation.json", validation)
    log("validate_outputs", validation["success"], f"pdf_bytes={validation['pdf_bytes']}, missing_cites={len(validation['missing_citations'])}, missing_figures={len(validation['missing_figures'])}")

    success = all(item["ok"] for item in checks.values()) and validation["success"]
    save_json(
        OUT_DIR / "phase8_log.json",
        {
            "phase": 8,
            "timestamp_note": f"time.time()={time.time()}",
            "inputs_summary": {
                "sections": len(sections_markdown),
                "selected_papers": len(selected),
                "used_citations": len(used_bibkeys),
            },
            "outputs_summary": checks,
            "validation": validation,
            "artifacts": {
                "figures": "runs/dev-phase8/figures/",
                "refs_bib": "runs/dev-phase8/refs.bib",
                "manuscript_tex": "runs/dev-phase8/manuscript.tex",
                "manuscript_pdf": "runs/dev-phase8/manuscript.pdf",
                "compile_log_summary": "runs/dev-phase8/compile_log_summary.json",
            },
            "success": success,
        },
    )
    append_state(
        OUT_DIR,
        "Phase8",
        f"Editor assembled PDF with {validation['valid_figure_count']} figures and {validation['used_citation_count']} cited keys",
        "Phase9 verifier and quick revision",
    )
    print(f"[Phase 8] all checks complete, success={success}")


if __name__ == "__main__":
    asyncio.run(main())
