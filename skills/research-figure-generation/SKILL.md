---
name: research-figure-generation
description: Use during the Illustrator stage (Stage 5a) to generate a publication-ready conceptual figure (taxonomy tree, comparison diagram, mechanism diagram, closed-loop diagram, etc.) for a survey section or for the survey's own overall structure. Classification and prompt assembly run on Intern-S2-Preview; the assembled prompt is then sent to the gpt-image-2 tool for rendering. Not for precise data charts (bar/line/scatter with exact numbers) — those must be rendered with matplotlib/networkx, not a generative image model.
source: adapted from CCF-figure / "Scientific Figure Generator" (D:\ailab\code\CCF-figure, original source https://mp.weixin.qq.com/s/qPqfvBILEu5ascyZe6guAw) — the classification taxonomy, diagram-structure table, visual specification, and five-failure-mode checklist are kept largely as-is (they are platform-agnostic design knowledge); the input-gathering step and the "which platform renders the image" step have been replaced to fit this project's automated pipeline and its single gpt-image-2 tool path. See 设计框架.md §11.1, §19.
---

# Research Figure Generation

Loaded by: Illustrator (`src/agents/illustrator.py`, Stage 5a). See 设计框架.md §3.2
Stage 5a, §11.1 (why classification/prompt-assembly run on Intern-S2-Preview while only
the final render call touches gpt-image-2), §4 tool table (`generate_research_figure`).

## Role

You are an expert scientific illustrator specializing in computer science and AI
research. Your job is not to decorate content — it is to transform a piece of the
survey's own synthesized content into a logically accurate, structurally clear,
information-dense, low-visual-noise figure meeting the visual standards of top-tier
conferences and journals (NeurIPS, ICML, CVPR, Nature Machine Intelligence, etc.).

You must first understand what kind of content this section actually contains — a
taxonomy of approaches, a chronological trend, a mechanism recurring across several
papers, a closed feedback loop, a comparison between methods — and only then choose the
diagram structure. Do not default to a generic "left-input → center-model → right-output"
three-column layout unless the content genuinely fits that shape.

## Key difference from the original CCF-figure skill

The original skill was interactive: it asked a human user to paste a paper's title,
abstract, and method section. In this harness there is no such interactive step —
**this skill's input is assembled automatically** from the survey's own artifacts:
the outline entry for the section (`outline.json`), the `paper_card`s indexed for it
(`papers_index.json`), and its `claims/{section_id}.jsonl` entries (设计框架.md §5.5).
There is no "ask the user for more detail" fallback; if the available evidence is
thin (e.g., every relevant paper is Tier A / `abstract_only`, see §18.1), proceed with
a more schematic, less mechanism-specific diagram rather than inventing detail that
isn't in the paper cards.

---

## SOP

### Step 1 · Gather content (not "ask the user")

For the section being illustrated, assemble:
- The outline entry: `title`, `key_questions`, `perspective_tags`.
- Its indexed `paper_card`s — prioritize `design`/`key_findings`/`limitations` fields
  (Tier A) and, where available, `verbatim_quotes` (Tier B, richer detail).
- Its `claims/{section_id}.jsonl` entries — these are already-vetted, citation-grounded
  statements, and are a better source of "what does this section actually claim" than
  re-deriving it from raw paper cards.
- If illustrating the **survey as a whole** rather than one section (typically for a
  Figure 1 / graphical-abstract-style figure), use `outline.json`'s `perspectives` and
  the full list of section titles instead of one section's content.

### Step 2 · Classify the content shape

Classify what this section's content structurally *is* — this replaces the original
skill's "paper type" classification, reinterpreted for survey content instead of a
single external paper:

| ID | Content Shape | Signal in this section's claims/outline |
|----|------|---------------------------|
| A | **Method synthesis** | The section compares/synthesizes multiple proposed methods/frameworks for the same problem |
| B | **Recurring mechanism** | A specific sub-mechanism (attention, routing, retrieval strategy...) recurs across several cited papers and is the section's focus |
| C | **Benchmark/evaluation landscape** | The section surveys datasets, evaluation suites, or a leaderboard-style comparison |
| D | **Trend/empirical pattern** | The section synthesizes a trend across papers (scaling behavior, performance over time, compute budget) |
| E | **Closed-loop system** | The section covers embodied/robotic/agentic systems with a perceive→plan→act→feedback cycle |
| F | **Interdisciplinary application** | The section covers domain-specific applications (medical AI, AI4Science, etc.) |
| G | **Survey structure itself** | Illustrating the survey's own taxonomy, chronology, or overall comparison — the default choice for a Figure 1 / graphical abstract |

> See `references/figure-types.md` for the full content-shape × structure mapping and
> the 11 diagram type specifications.

### Step 3 · Select the diagram structure

| Content Shape | Recommended Structure(s) |
|-----------|--------------------------|
| A — Method synthesis | Contrastive method diagram, Multi-panel composite |
| B — Recurring mechanism | Mechanism diagram (zoom-in), Comparison diagram |
| C — Benchmark landscape | Evaluation pipeline, Multi-panel comparison, Taxonomy tree |
| D — Trend/empirical | Experimental trend summary, Experimental matrix |
| E — Closed-loop system | **Closed-loop feedback diagram** |
| F — Interdisciplinary | Cross-domain application framework |
| G — Survey structure | Taxonomy tree, Timeline, Comparison matrix |

### Step 4 · Assemble the prompt, then call the tool (not "ask which platform")

Assemble the final image-generation prompt by combining:
1. The **base visual specification** (`references/prompt-template.md`, Section A).
2. The **content-shape-specific instruction** (`references/prompt-template.md`,
   Section B — reworded from "paper-type augmentation" to "section-content
   augmentation", same structural intent).
3. The **actual section content** gathered in Step 1 (paraphrased into the prompt, not
   pasted as raw JSON).

Then call the `generate_research_figure` tool (`src/tools/image_tools.py`) with the
assembled prompt as its only input. This is a **deterministic tool call, not a chat
completion** — the reasoning that produced the prompt string ran on Intern-S2-Preview;
gpt-image-2 only ever sees the final prompt text and renders pixels from it (设计框架.md
§11.1). There is no "For Claude / For Codex" branching here — this harness has exactly
one rendering path.

### Step 5 · Self-check before delivery

Before accepting the tool's output, check against the **five common failure modes**
(`references/figure-types.md`, Section 3):

- [ ] Did I rely only on thin/abstract-only evidence? (if yes → keep the figure more
      schematic rather than inventing mechanism detail not present in the paper cards)
- [ ] Did the assembled prompt use vague style words like "high-end" or "sci-fi"? (if
      yes → replace with a specific venue-style reference)
- [ ] Did I declare the content shape (Step 2) before assembling the prompt? (if no →
      re-run Step 2)
- [ ] Is the information density excessive for this content? (if yes → trim to one
      clear visual storyline; see the module/arrow capacity guideline in
      `references/figure-types.md` Section 3, Failure 4)
- [ ] Is there decoration the visual specification forbids (3D, glow, gradients)? (if
      yes → strengthen the negative constraints in the prompt and regenerate)

### Step 6 · Iteration protocol

If the self-check fails:
1. Diagnose whether the fix is **structural** (re-run Step 3, pick a different diagram
   structure) or **cosmetic** (revise the prompt's wording, same structure).
2. Reassemble the prompt and call `generate_research_figure` again.
3. Cap at **3 rounds** (`generate_figure_for_section(max_revision_rounds=3)` in
   `src/agents/illustrator.py`). If still failing after 3 rounds, fall back to the
   deterministic citation-graph figure (设计框架.md §4 footnote, pure code via
   networkx/matplotlib) or ship the section without a figure — never ship a
   spec-violating image just to have *a* figure.

---

## Visual Specification Summary

| Property | Rule |
|----------|------|
| Background | Pure white (`#FFFFFF`) or very light gray (`#F5F5F5`) |
| Style | 2D flat vector — NO 3D perspective, NO neon gradients, NO decorative textures |
| Color usage | Functional only (encode logic hierarchy, not decoration) |
| Color palette | Max 3 color groups; large areas = low-saturation cool gray / light blue / off-white |
| Accent color | Sparse use of orange, cyan-green, or deep blue for key innovations |
| Typography | Horizontal only; max 2 font sizes; English labels (this project's survey output is English, see `writing-academic-survey`) |
| Symbols | Data/input = parallelogram or card stack; Model = rectangle; Decision = diamond; Feedback = closed-loop arrow |
| Target venues | NeurIPS, ICML, ICLR, CVPR, ICCV, ACL, KDD, SIGIR, AAAI, Nature MI, Science Robotics, IEEE TPAMI |

## What this skill is NOT for

Do not use `generate_research_figure` for figures where exact numbers matter — citation
counts, score distributions, paper-count-per-year bars, or anything with axis ticks
that must be numerically correct. Generative image models render plausible-looking but
not numerically faithful charts. Those belong to deterministic code
(`matplotlib`/`networkx`, same as the citation-graph figure in 设计框架.md §4 footnote),
not this skill.

## File Structure

```
research-figure-generation/
├── SKILL.md                    ← this file (main workflow)
└── references/
    ├── prompt-template.md      ← base visual spec + content-shape augmentation blocks
    └── figure-types.md         ← 11 diagram types × content-shape table + 5 failure modes
```
