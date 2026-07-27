---
name: survey-validation-gates
description: Use during the Verifier stage (Stage 4) to run the hard, deterministic-first quality gates on a drafted section or the assembled manuscript — word/reference counts against the active scale tier, citation-BibTeX consistency, citation-utilization rate, citation-distribution shape, process-leakage detection, and cross-section redundancy — before a section can be marked verified.
source: hard-gate criteria adapted from https://github.com/huangwb8/ChineseResearchLaTeX/tree/main/skills/systematic-literature-review's validation step (word/reference-count gates, process-leakage check, citation-distribution check); redundancy and citation-utilization checks are new, added for this project's claim-ledger/word-budget mechanism (设计框架.md §18.3, §5.5)
---

# Survey Validation Gates

Loaded by: Verifier (`src/agents/verifier.py`, Stage 4). Runs **per section, as soon as
Writer produces it** — this is a pipeline stage, not a single end-of-run pass (设计框架.md
§3.2 Stage 4). Prefer deterministic checks (plain code, no model call) wherever
possible; only escalate to a model judgment when a deterministic check flags something
ambiguous (e.g., "does this claim actually follow from the cited abstract").

## Gate 1 — Scale conformance (deterministic)

Check the manuscript-so-far against the active tier in `config/scale_tiers.yaml`:

| Tier | Target words | Target references |
| --- | --- | --- |
| `comprehensive` (default) | 10,000-15,000 | 80-150 |
| `standard` | 6,000-10,000 | 50-90 |
| `focused` | 3,000-6,000 | 30-60 |

Also check required sections are present: Abstract, Introduction, at least
`target_sections[0]` subtopic sections, Discussion, Future Directions, Conclusion.

## Gate 2 — Citation/BibTeX consistency (deterministic)

Every `\cite{key}` in the drafted text must resolve to an entry in `refs.bib`, and vice
versa flag `refs.bib` entries that were never cited (feeds Gate 4). Case-insensitive key
matching, since BibTeX itself is case-insensitive for keys but authors are not always
consistent about casing.

## Gate 3 — Claim support check (deterministic filter, then selective model judgment)

For every entry in `claims/{section_id}.jsonl` (设计框架.md §5.5): confirm its
`citations` all exist in `refs.bib`. Then do a fast deterministic pre-filter — keyword/
phrase overlap between the claim text and the cited paper_card's `key_findings`/
`design`/`limitations` fields. Only claims that fail this cheap overlap check get
escalated to a model call asking "does the cited evidence actually support this specific
claim, or is it overgeneralized?" — this keeps token cost down given a survey may carry
hundreds of claims. Set/update `support_level` (`strong`/`medium`/`weak`/`unsupported`)
accordingly; anything landing on `unsupported` blocks the section from `status=verified`.

## Gate 4 — Citation utilization (deterministic, 设计框架.md §18.3)

From `word_budget.csv`: what fraction of `target_words > 0` rows were never actually
cited in the final text? Target: uncited fraction < 15% (see
`config/scale_tiers.yaml: scoring.citation_utilization_target`). Exceeding this means
Writer is under-using the corpus Corpus Builder assembled — send back for revision
rather than accepting a thin, narrow-citing draft.

## Gate 5 — Citation distribution shape (deterministic)

Count, across the section: what fraction of `\cite{...}` calls are single-key vs.
multi-key, and flag any call with more than ~6 keys. Target from
`writing-academic-survey/references/citation-discipline.md`: roughly 70% single / 25%
grouped / <20% as an end-of-paragraph summary. If single-citation share drops
noticeably below ~65%, send the section back with the specific offending sentences
flagged.

## Gate 6 — Process-leakage detection (deterministic keyword scan)

Scan the drafted text for the forbidden phrases listed in
`writing-academic-survey/references/abbreviation-and-style.md` ("this survey is based
on N papers", "after deduplication", "we ultimately selected", "search -> dedup ->
score -> select -> write", bare mentions of "relevance scoring"/"word budget" as
meta-operations). Any hit is an automatic fail — this is not a style nitpick, it directly
undermines the "reads like a normal academic survey" quality bar the harness is judged
on.

## Gate 7 — Cross-section redundancy (n-gram overlap, deterministic)

Compute n-gram or key-sentence overlap between the current section and already-verified
sections. High overlap usually means two parallel Writer sub-agents both leaned on the
same popular paper's same finding — flag for a rewrite of the more redundant side rather
than accepting duplicated content padding out the total word count.

## What happens on failure

Produce a structured punch list (one entry per failed gate/claim/sentence, with enough
detail for Writer to act on directly — file, offending text, and the specific fix
needed), set the section's `outline.json` status to `needs_revision`, and hand back to
Writer. Cap revision rounds at 2 per section (loop-until-dry with a hard ceiling,
设计框架.md §3.2 Stage 4) to keep the 24-hour budget from being consumed by an
open-ended polishing loop — if gates still fail after 2 rounds, ship the best available
draft and record the residual issues in `report.json` rather than looping indefinitely.
