---
name: survey-outline-design
description: Use during Planner's outline-generation task (Stage 1) to turn a normalized research topic into a section structure for the survey. Covers perspective discovery grounded in real retrievable literature (not the model's parametric assumptions), perspective-guided question generation, MECE-based merging of overlapping or fragmented sections, and sizing the outline to the active scale tier. Not for assigning specific papers to sections — that is Corpus Builder's job (Stage 2a).
source: methodology grounded in STORM (Shao et al., "Assisting in Writing Wikipedia-like Articles From Scratch with Large Language Models", NAACL 2024, arXiv:2402.14207) and its Co-STORM extension, the MECE principle (Minto, McKinsey — mutually exclusive, collectively exhaustive structuring), and SurveyX's outline-generation stage (Liang et al., KDD 2025, arXiv:2502.14776). See 设计框架.md §14.1, §19.
---

# Survey Outline Design

Loaded by: Planner (`src/agents/planner.py:generate_outline`, Stage 1). Tools available:
`search_literature`, `get_citation_network`. See 设计框架.md §3.2 Stage 1, §3.4 (Plan-mode
checkpoint), §3.5 (intake schema).

## Why this exists

Every other pipeline stage has a dedicated skill; outline design is arguably the
highest-leverage decision in the whole pipeline (a bad section structure caps how good
the final survey can be, no matter how well Writer/Verifier do their jobs downstream)
and previously had no documented SOP of its own. This skill fills that gap.

## Core idea, adapted from STORM

STORM's central insight is that a good outline doesn't come from asking one LLM call
"what should the sections be" — it comes from **discovering multiple perspectives on
the topic first, asking what each perspective would want answered, and only then
building the outline from what's actually grounded in retrievable evidence**. STORM did
this against Wikipedia; we do it against Sciverse. Two things are different here from
the original STORM pipeline: (1) we do not have an interactive human in the loop to
simulate a multi-turn conversation, so we compress STORM's "simulated conversation"
into one grounded round per perspective (see Step 2); (2) we are producing an ACM
survey, not a Wikipedia article, so the outline must also satisfy the section-count and
reference-quota targets of the active scale tier (`config/scale_tiers.yaml`).

## SOP

### Step 1 · Perspective Discovery

Run 2-4 `search_literature` queries aimed at finding **existing surveys/reviews** on
the topic (append "survey", "review", or "a systematic review of" to the topic phrase;
`meta-search` filtered to high `citation_count` works well here). From the hits:

- If prior surveys exist: look at how they are structured (their section
  titles/abstracts, inferred from the search results) and extract the **recurring
  organizing angles** — e.g., "by method family", "by application domain", "by
  evaluation approach", "chronologically". These are your candidate perspectives.
- If no prior surveys exist (a genuinely under-surveyed or very new topic): mine
  perspectives instead from how the **individual highly-cited papers** in the area
  frame their own related-work sections and contributions — the diversity of framings
  across several papers substitutes for a single survey's table of contents.

Aim for **4-6 perspectives**. Do not just copy one single prior survey's structure
wholesale — STORM's own evaluation found that outlines synthesizing across multiple
sources beat single-source copying; if only one prior survey exists, deliberately look
for a second organizing angle from the individual-paper framings above.

### Step 2 · Perspective-Guided Question Generation (compressed STORM conversation)

For each perspective, generate 2-3 "what would an expert holding this perspective want
this survey to answer" questions. This is a one-shot compression of STORM's simulated
multi-turn conversation (appropriate given this pipeline has no human to converse with
in real time) — write the questions as if a domain expert with that specific lens were
asking them, not as generic topic questions.

### Step 3 · Evidence-Grounding Check

For a sample of the generated questions (not necessarily every single one), run
`search_literature` to confirm the question is actually answerable from retrievable
literature. A question that sounds reasonable but returns near-zero relevant hits is a
signal to either drop it, broaden it, or flag it in the outline's assumptions — an
outline section built on a question nobody has published on will starve Corpus Builder
of papers to select for that section (设计框架.md §18.4: each section needs
`refs_per_section` papers, typically 8-15 at the `comprehensive` tier).

### Step 4 · MECE-Based Outline Synthesis

Synthesize the perspectives and grounded questions into a draft list of sections, then
explicitly check it against **MECE** (Mutually Exclusive, Collectively Exhaustive —
see `references/mece-and-perspective-checklist.md` for the full checklist):

- **Mutually Exclusive**: no two sections should be answerable by mostly the same set
  of papers or covering the same key question from a different angle. If two candidate
  sections would compete for the same evidence, merge them.
- **Collectively Exhaustive**: every well-evidenced perspective/question from Steps 1-3
  should have a home in some section. If a question survived the grounding check in
  Step 3 but doesn't fit any current section, either add a section or fold it into the
  closest existing one — don't let grounded material fall through the cracks.

### Step 5 · Size to the Scale Tier

Check the resulting section count against `config/scale_tiers.yaml`'s
`target_sections` range for the active tier (typically 7-10 for `comprehensive`). If
you have significantly more well-evidenced sections than the tier allows, merge the
least-evidenced ones first (per MECE, not by arbitrary cutoff); if you have fewer,
either the topic is inherently narrower than the tier assumes (note this in an
`assumptions`-style field so a human can consider downgrading the tier) or a perspective
was under-explored in Step 1 — go back and search again before shrinking the outline.

### Step 6 · Order and Tag

Order sections so the narrative flows (foundational/historical context first, open
challenges/future directions last is a safe default, but follow what the perspectives
actually suggest). Set `needs_figure: true` on at least one section (or treat the whole
survey as needing a Figure 1, see `research-figure-generation`), and on any section
whose questions are inherently comparative/structural (taxonomy, mechanism comparison,
closed-loop systems, benchmark landscapes).

## Handling difficult topics

- **Topic too broad** (Step 1 surfaces 10+ plausible perspectives): keep only the
  perspectives with the strongest grounding from Step 3, and note in the outline which
  perspectives were dropped and why — this is useful context for Verifier's coverage
  check later (设计框架.md §3.2 Stage 4) and for a human reviewing the Plan-mode
  checkpoint (§3.4).
- **Topic too narrow** (Step 1 surfaces <3 perspectives, or Step 3 grounding checks
  mostly fail): do not force a `comprehensive`-tier outline onto a topic that can't
  support it. Either broaden the topic slightly (and record this as an assumption,
  consistent with how Task Intake, Stage 0, already handles ambiguity) or recommend
  downgrading to `standard`/`focused` scale tier.
- **User feedback during the Plan-mode checkpoint**: handled by
  `templates.py:planner_outline_revision_task` — only re-run the steps above for the
  parts of the outline the feedback actually touched, not the whole outline.

## Common outline failure modes (self-check before finalizing)

See `references/mece-and-perspective-checklist.md` for the full checklist; the five
most common are:

1. **Single-source copying** — the outline is just one prior survey's table of
   contents relabeled. Fix: go back to Step 1 and add a second perspective source.
2. **Ungrounded sections** — a section sounds reasonable but Step 3 found little
   retrievable literature for it. Fix: broaden, merge, or flag it explicitly.
3. **Overlapping sections** — two sections would draw on mostly the same papers. Fix:
   merge per the ME half of MECE.
4. **Silent gaps** — a well-evidenced perspective from Step 1 has no corresponding
   section. Fix: add or fold in per the CE half of MECE.
5. **Tier mismatch** — section count doesn't match `config/scale_tiers.yaml`'s
   `target_sections` range, which will starve or overload downstream Corpus Builder
   quotas. Fix: Step 5.
