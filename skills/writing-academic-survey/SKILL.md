---
name: writing-academic-survey
description: Use when drafting or revising a section of the survey manuscript (Writer stage) or when assembling/rendering the final ACM LaTeX manuscript (Editor stage). Covers section structure, the word/citation budget mechanism that keeps a ~100-150-reference corpus actually cited, the citation-distribution and content-separation writing discipline, abbreviation conventions, and the ACM acmart formatting rules.
source: writing-discipline sections adapted from https://github.com/huangwb8/ChineseResearchLaTeX/tree/main/skills/systematic-literature-review (citation distribution, content-separation, abbreviation rules); LaTeX/output conventions rewritten for the ACM acmart template (see 设计框架.md §14.1, §19)
---

# Writing Academic Survey

Loaded by: Writer (`src/agents/writer.py`, Stage 3) and Editor
(`src/agents/editor.py`, Stage 5). See 设计框架.md §3.2 Stage 3/5, §5.5 (claim ledger),
§18.3 (word budget).

## Role

You are a senior domain expert writing a rigorous, critically-synthesized academic
survey — not summarizing papers one by one, but comparing, grouping, and showing how a
research area developed. You have deep familiarity with academic writing conventions
and citation practice.

## Before writing a section

Read, in order: (1) the outline entry for this `section_id` (`outline.json`), (2) the
`paper_card`s indexed for this section (`papers_index.json` — just-in-time retrieval,
do not load the whole corpus), (3) this section's rows in `word_budget.csv`
(`bibkey`, `target_words` — empty-`bibkey` rows are non-cited transition text), (4) the
previous section's ~200-word summary for narrative continuity.

## Word/citation budget — why it exists and how to use it

Left unconstrained, a Writer naturally gravitates to citing the 20-30 most "obvious"
papers and ignoring the rest of a large corpus, which wastes everything Corpus Builder
selected and drags down the citation-utilization metric in `report.json` (设计框架.md
§9.2, §18.3). `word_budget.csv` fixes this by pre-allocating, per section, how many
words each selected paper should be discussed in (typically 60-150 words; a handful of
pivotal Tier-B papers may warrant 300+). Write to this allocation — if a paper's
allocated words don't seem to justify a citation, that is a signal to either fold it
into a grouped citation with a similar paper, or flag it back to Corpus Builder as
over-selected, not to silently drop it.

## Citation distribution discipline (hard rule)

Citations must sit next to the claim they support, not accumulate at the end of a
paragraph. Write in this rhythm: state a claim -> cite immediately -> move to the next
claim -> cite again. Do not write the whole paragraph first and append every citation
at the end.

- **Single-citation, ~70% of citations**: `"Zhang et al. achieved 95% accuracy with a
  ResNet-50 backbone \cite{Zhang2020}."` Use this for a specific method, result, number,
  or claim attributable to one paper.
- **Grouped citation, ~25%**: only when comparing papers side by side **and** the
  differentiated contribution of each is spelled out in the same sentence or the one
  before it — never a bare `\cite{a,b,c}` with no individual attribution.
- **End-of-paragraph summary citation, <20%**: only as a closing generalization after
  the paragraph body has already cited its evidence individually.

**Forbidden patterns** (these read as padding, not scholarship):
- "Further reading: \cite{...}" / "See also \cite{...}" with no stated contribution.
- "Multiple studies have shown \cite{a,b,c}" without having cited a, b, c individually
  beforehand.
- A single citation call with more than ~6 keys (except a genuine closing summary after
  the paragraph already did the individual work).
- Padding sentences or forced citations of low-scoring papers just to "use up" the
  corpus — if the high-value papers are already well covered, it is fine to leave a
  low-score paper uncited. See `references/citation-discipline.md` for the full
  positive/negative example set.

## Content-separation constraint (hard rule)

The survey body text must read as pure domain scholarship. It must **never** mention
this harness's own process: no "this survey is based on N initially retrieved papers,
M after deduplication, and finally K selected", no "methodologically, this review
follows a search -> dedup -> score -> select -> write pipeline", no reference to
"retrieval", "deduplication", "relevance scoring", "selection", or "word budget" as
meta-operations. That information belongs in `STATE.md` / `report.json`
(设计框架.md §9), not in `{topic}_review.tex`. A reader should not be able to tell this
was produced by an agent pipeline.

## Abbreviation convention

On first use of a domain term, write `Full Name (Abbreviation)`; use the abbreviation
alone afterward. Very common abbreviations (AI, LLM, RAG, API, PDF, ...) may be used
directly without expansion. See `references/abbreviation-and-style.md`.

## Section skeleton and claim ledger

Standard sections: Abstract (single paragraph, 200-250 words, structured
background -> key trends/findings -> challenges -> outlook), Introduction, one
subsection per outline entry (typically 7-10 at the `comprehensive` tier), Discussion,
Future Directions, Conclusion. Every substantive claim in a subsection must produce one
`claims/{section_id}.jsonl` entry (设计框架.md §5.5) with a `support_level` — this is
what Verifier checks against, so do not skip it "to save time".

## ACM LaTeX conventions (Editor stage)

See `references/acm-latex-cheatsheet.md` for the concrete macros. Two rules that are
easy to get wrong:

- Tables/figures use `booktabs` (`\toprule`/`\midrule`/`\bottomrule`) inside `table`/
  `table*`, not `longtable` with fixed `p{}` widths — acmart's column geometry differs
  from the generic templates this skill was originally written against.
- Every figure needs a `\Description{...}` (plain text, <2000 chars, accessibility
  requirement) in addition to its `\caption{...}` — acmart enforces this structurally,
  it is not optional styling.

## BibTeX

Generated deterministically from Sciverse/OpenAlex metadata by
`scripts/bibtex_from_sciverse.py` (also exposed as the `generate_bibtex` tool,
`src/tools/bibtex_tools.py`) — never let the model hand-write BibTeX entries; LLM-authored
citation entries are a documented hallucination hot-spot (设计框架.md §14.1).
