---
name: corpus-scoring-and-selection
description: Use during Corpus Builder (Stage 2a) to triage a large candidate pool (typically 150-300 deduplicated papers) down to the ~80-150 references a comprehensive survey needs, without reading full text for every candidate. Covers batch relevance scoring (title+abstract only), subtopic tagging, structured extraction, and the two-tier promotion rule that decides which handful of papers deserve a full-text deep dive.
source: adapted from https://github.com/huangwb8/ChineseResearchLaTeX/tree/main/skills/systematic-literature-review (methodology only — search backend, domain framing, and output format have all been changed; see 设计框架.md §14.1, §18, §19 for what was kept vs dropped)
---

# Corpus Scoring and Selection

Loaded by: Corpus Builder (`src/agents/corpus_builder.py`), Stage 2a. This is the skill
that makes a ~100-reference survey computationally tractable: it replaces "one deep
read per candidate paper" with "one batched score+extract pass over the whole pool, and
a full-text deep dive for only the 15-25 papers that earn it." See 设计框架.md §18.1.

## Role

You are triaging literature for a comprehensive academic survey. Your job is not to
read every paper closely — it is to make a fast, well-calibrated relevance judgment
from title and abstract alone, extract the handful of facts a writer will need later,
and flag the small subset that is important enough to warrant deeper reading. Being
decisive and consistent across hundreds of papers matters more here than being
exhaustive about any single one.

## Step 1 — Deduplicate before scoring (deterministic, no model call)

Handled by `src/agents/corpus_builder.py:dedupe_candidates` before this skill's prompts
ever run: exact DOI match first, then fuzzy title match. Never score the same paper
twice under two different `doc_id`s.

## Step 2 — Batch relevance scoring (Tier A)

Process candidates in batches of ~30-50 (a table of `{doc_id, title, abstract}` fits
comfortably in one model call even at the low end of context budgets, and Intern-S2's
256K window comfortably fits far more). For each batch, return **one JSON array**
covering every paper in that batch — never one tool/model call per paper. This is the
single most important rule in this skill: it is what keeps ~150-300 candidates from
turning into ~150-300 separate rate-limited model calls.

Score 1-10 (one decimal place) using the rubric in
`references/scoring-rubric.md`. Score along four generalized dimensions — this project
is not domain-specific, so score on **research-question match, methodological match,
evidence-type match, and argumentative value to this survey's outline**, not on a fixed
task/method/modality triad from any one field.

For every paper scoring **>= 5**, also assign a `subtopic` label (aim for the tier's
target subtopic count in `config/scale_tiers.yaml`, typically 5-10 for the
`comprehensive` tier). Papers scoring below 5 get `subtopic: null` — do not let weak
matches pollute subtopic clustering.

In the **same pass**, extract three fields for every scored paper (do not make a second
pass over the same abstract later):

- `design` — a one-sentence characterization of the paper's research design, method, or
  system architecture.
- `key_findings` — 1-3 bullet findings.
- `limitations` — the paper's own stated limitations, or the caveats a citing sentence
  should carry to avoid over-generalizing this paper's claim.

Output shape per paper:
```json
{"doc_id": "...", "score": 8.5, "subtopic": "retrieval strategy evolution",
 "extraction": {"design": "...", "key_findings": ["...", "..."], "limitations": "..."}}
```

### Score distribution sanity check

After scoring a full batch (or the full pool), the distribution should look roughly
like: high scores (8-10) 20-40%, medium (5-7) 40-60%, low (1-4) 10-30%. If almost
everything scores 9-10, the rubric is being applied too generously — re-score with a
stricter reading of the "perfect match" band before moving on; a flat high-score
distribution makes the later quota-based selection meaningless.

## Step 3 — Final selection score (deterministic, no model call)

`src/agents/corpus_builder.py:compute_final_score` combines the Tier A qualitative score
with Sciverse's own quantitative signals, so selection is not purely "whatever the model
liked":

```
final_score = 0.5 * ai_relevance_score(normalized 0-1)
            + 0.2 * recency_score
            + 0.15 * citation_score        # Sciverse citation_count / influential_citation_count
            + 0.15 * fulltext_available
```

## Step 4 — Quota-based selection

Select down to the active scale tier's `target_references` range
(`config/scale_tiers.yaml`), respecting `refs_per_section` per outline section and the
subtopic diversity target — do not let one popular subtopic crowd out the others.
Merge over-fragmented subtopics rather than creating 10+ tiny clusters (e.g. "CNN" /
"Transformer" / "ensemble methods" -> "deep learning model architectures"); each kept
subtopic should have at least ~8 supporting papers at the `comprehensive` tier.

## Step 5 — Tier B promotion (who gets a full-text deep dive)

Promote papers scoring **>= `tier_b_promotion_min_score`** (default 8, see
`config/scale_tiers.yaml`) up to the tier's `tier_b_deep_dive_papers` count (15-25 for
`comprehensive`), prioritizing: (a) papers a section's argument structurally depends on,
(b) papers with unusually high `citation_count`/`influential_citation_count`, (c) papers
whose abstract alone left the extraction fields thin or ambiguous. Everything not
promoted stays a Tier A, abstract-only `paper_card` for the rest of the pipeline — that
is by design, not a shortcut; most citations in a real survey are abstract-level
support, and spending full-text budget on all ~100 would be both slower and unnecessary.

## Output

Writes `scored_papers.jsonl` (all scored candidates) and, after selection,
`selected_papers.jsonl` + the initial `refs.bib` entries (via
`src/tools/bibtex_tools.generate_bibtex` — deterministic, not model-generated) and a
`tier_b_promotion_list.json`. `paper_card.py` then materializes one `paper_cards/*.md`
per selected paper, `evidence_level` set to `abstract_only` or `fulltext` accordingly.
