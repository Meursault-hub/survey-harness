---
name: latex-fixing-playbook
description: Use during the Editor stage (Stage 5) when pdflatex/bibtex fails to compile the assembled manuscript. Covers the TEXINPUTS/BSTINPUTS pattern for referencing the ACM template without copying its files, the compile-error-to-fix mapping table, and the bounded self-healing retry loop.
source: TEXINPUTS/BSTINPUTS-over-copying engineering pattern adapted from https://github.com/huangwb8/ChineseResearchLaTeX/tree/main/skills/systematic-literature-review; error-to-fix table is project-original, scoped to acmart (设计框架.md §17, §19)
---

# LaTeX Fixing Playbook

Loaded by: Editor (`src/agents/editor.py`, Stage 5), specifically
`compile_and_self_heal`. See 设计框架.md §7.3 (sandbox subprocess allowlist), §10
(compile pipeline), §17 (fault reference table).

## Reference the template, don't copy it

Point `TEXINPUTS`/`BSTINPUTS` at the ACM template directory (`ACM_TEMPLATE_DIR`,
`config/settings.py`) instead of copying `acmart.cls`/`ACM-Reference-Format.bst` into
every `runs/{run_id}/` workspace:

```bash
export TEXINPUTS="$ACM_TEMPLATE_DIR:$TEXINPUTS"
export BSTINPUTS="$ACM_TEMPLATE_DIR:$BSTINPUTS"
pdflatex -interaction=nonstopmode manuscript.tex
```

This keeps every run's workspace small and guarantees all runs compile against the
exact same template version. If `.bst` is missing from `ACM_TEMPLATE_DIR`, fail loudly
immediately rather than silently falling back to a default style file.

## Compile order

```
pdflatex -interaction=nonstopmode manuscript.tex
bibtex manuscript
pdflatex -interaction=nonstopmode manuscript.tex
pdflatex -interaction=nonstopmode manuscript.tex   # 2nd pass resolves cross-references
```

## Error -> fix mapping

| Log message contains | Likely cause | Fix |
| --- | --- | --- |
| `Citation ... undefined` | bibkey typo, or bibtex pass skipped | Check `\cite{key}` spelling against `refs.bib`; re-run `bibtex` + two `pdflatex` passes |
| `! LaTeX Error` + mentions a package/typeface | acmart forbids `lmodern`/`ltimes` and margin/spacing overrides | Remove the offending package/override — acmart's rules explicitly disallow template modification, do not "fix" by loosening its constraints |
| `Undefined control sequence` | a macro not defined by acmart was used (e.g. from a non-acmart template this content was adapted from) | Replace with the acmart equivalent (see `writing-academic-survey/references/acm-latex-cheatsheet.md`) |
| Special characters (`& % $ # _ { } ~ ^ \`) appearing raw in a citation/table cell | Text pulled from Sciverse/MinerU metadata wasn't LaTeX-escaped | Escape at BibTeX/table-generation time (`bibtex_from_sciverse.py`), not by hand-patching the compiled `.tex` |
| Missing figure file | figure path from `get_resource` wasn't copied into `runs/{run_id}/figures/` before compile, or the download failed | Degrade gracefully: drop the `figure` environment or replace with a text description, don't let one missing image fail the whole compile |
| Unicode character errors under `pdflatex` | non-ASCII text (e.g. an author name with diacritics beyond Libertine's coverage) | Escape/transliterate, or switch this run to `xelatex` (verified available locally, 资料.md §7) |

## Self-healing loop

1. Run the compile order above; on success, stop.
2. On failure, parse only the `! LaTeX Error` / `Undefined control sequence` /
   `Citation ... undefined` lines out of the `.log` (never feed the full log back to the
   model — truncate per §4.2's `safe_tool_result` convention).
3. Feed those lines to an Editor agent-loop turn with this skill loaded; it proposes a
   patch to `.tex`/`.bib` only (never to `acmart.cls`/`.bst`).
4. Apply the patch, recompile, repeat.
5. Cap at 5 rounds (`compile_and_self_heal(max_rounds=5)`). If still failing, keep the
   last successfully-compiled PDF (if any) plus the error report — never ship a
   partially-patched, uncompilable `.tex` as the final artifact.

## What NOT to touch

Never modify `acmart.cls`, `ACM-Reference-Format.bst`, margins, spacing, or the
Libertine typeface requirement — acmart's own documentation states modified templates
will be rejected; treat that as a hard constraint on what a "fix" is allowed to do.
