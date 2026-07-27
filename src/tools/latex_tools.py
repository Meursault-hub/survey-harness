"""compile_latex — the pdflatex/bibtex/xelatex subprocess wrapper. See 设计框架.md §7.3
(sandbox subprocess allowlist), §10 (compile pipeline), §17 (fault reference table).

Follows systematic-literature-review's TEXINPUTS/BSTINPUTS pattern (设计框架.md §19):
reference the ACM template directory via environment variables instead of copying
acmart.cls/.bst into every run directory.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any


def _template_env(acm_template_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    template = str(acm_template_dir.resolve())
    sep = os.pathsep
    suffix = sep + os.pathsep
    env["TEXINPUTS"] = template + suffix + env.get("TEXINPUTS", "")
    env["BSTINPUTS"] = template + suffix + env.get("BSTINPUTS", "")
    return env


def _run_command(command: list[str], run_dir: Path, env: dict[str, str], timeout: int) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            cwd=run_dir,
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        return {
            "command": command,
            "returncode": completed.returncode,
            "stdout_tail": completed.stdout[-4000:],
            "stderr_tail": completed.stderr[-4000:],
        }
    except FileNotFoundError as e:
        return {"command": command, "returncode": 127, "stdout_tail": "", "stderr_tail": repr(e)}
    except subprocess.TimeoutExpired as e:
        return {
            "command": command,
            "returncode": 124,
            "stdout_tail": (e.stdout or "")[-4000:] if isinstance(e.stdout, str) else "",
            "stderr_tail": (e.stderr or "")[-4000:] if isinstance(e.stderr, str) else repr(e),
        }


def _parse_log(log_text: str) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for line in log_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("!") or "Fatal error" in stripped:
            errors.append(stripped)
        if "LaTeX Warning:" in stripped or "Package natbib Warning:" in stripped:
            warnings.append(stripped)
        if "Citation" in stripped and "undefined" in stripped:
            warnings.append(stripped)
    return {"errors": errors[:50], "warnings": warnings[:100]}


def _has_unresolved_aux(run_dir: Path, stem: str) -> bool:
    aux_path = run_dir / f"{stem}.aux"
    if not aux_path.exists():
        return False
    text = aux_path.read_text(encoding="utf-8", errors="replace")
    return "??" in text


def compile_latex(run_dir: Path, tex_filename: str, acm_template_dir: Path) -> dict:
    """Runs pdflatex -> bibtex -> pdflatex -> pdflatex with TEXINPUTS/BSTINPUTS set to
    acm_template_dir. Returns {success, errors: [...], warnings: [...]} parsed from the
    .log file (never returns the full raw log — see §4.2 truncation policy)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    tex_path = run_dir / tex_filename
    if not tex_path.exists():
        return {"success": False, "errors": [f"{tex_filename} does not exist"], "warnings": [], "commands": []}

    stem = tex_path.stem
    env = _template_env(acm_template_dir)
    engine = "pdflatex"
    commands = [
        [engine, "-interaction=nonstopmode", "-halt-on-error", tex_filename],
        ["bibtex", stem],
        [engine, "-interaction=nonstopmode", "-halt-on-error", tex_filename],
        [engine, "-interaction=nonstopmode", "-halt-on-error", tex_filename],
    ]
    results = [_run_command(cmd, run_dir, env, timeout=90) for cmd in commands]

    log_path = run_dir / f"{stem}.log"
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    parsed = _parse_log(log_text)
    pdf_path = run_dir / f"{stem}.pdf"
    bibtex_failed = results[1]["returncode"] not in (0, 1)
    success = (
        pdf_path.exists()
        and pdf_path.stat().st_size > 20_000
        and results[0]["returncode"] == 0
        and results[2]["returncode"] == 0
        and results[3]["returncode"] == 0
        and not bibtex_failed
        and not parsed["errors"]
        and not _has_unresolved_aux(run_dir, stem)
    )
    undefined_citations = sorted(set(re.findall(r"Citation `([^']+)' undefined", log_text)))
    return {
        "success": success,
        "engine": engine,
        "pdf_path": str(pdf_path) if pdf_path.exists() else None,
        "pdf_bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
        "errors": parsed["errors"],
        "warnings": parsed["warnings"],
        "undefined_citations": undefined_citations,
        "commands": results,
    }


def compile_latex_with_fallback(run_dir: Path, tex_filename: str, acm_template_dir: Path) -> dict[str, Any]:
    """Compile with pdflatex first, then xelatex if pdflatex fails."""
    first = compile_latex(run_dir, tex_filename, acm_template_dir)
    if first.get("success"):
        return first

    tex_path = run_dir / tex_filename
    stem = tex_path.stem
    env = _template_env(acm_template_dir)
    commands = [
        ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_filename],
        ["bibtex", stem],
        ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_filename],
        ["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex_filename],
    ]
    results = [_run_command(cmd, run_dir, env, timeout=90) for cmd in commands]
    log_path = run_dir / f"{stem}.log"
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    parsed = _parse_log(log_text)
    pdf_path = run_dir / f"{stem}.pdf"
    success = (
        pdf_path.exists()
        and pdf_path.stat().st_size > 20_000
        and results[0]["returncode"] == 0
        and results[2]["returncode"] == 0
        and results[3]["returncode"] == 0
        and not parsed["errors"]
        and not _has_unresolved_aux(run_dir, stem)
    )
    return {
        "success": success,
        "engine": "xelatex",
        "pdf_path": str(pdf_path) if pdf_path.exists() else None,
        "pdf_bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
        "errors": parsed["errors"],
        "warnings": parsed["warnings"],
        "undefined_citations": sorted(set(re.findall(r"Citation `([^']+)' undefined", log_text))),
        "commands": results,
        "fallback_from": first,
    }
