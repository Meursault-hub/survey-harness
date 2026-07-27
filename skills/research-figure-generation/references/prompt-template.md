# Research Figure Prompt Template

> Adapted from CCF-figure (`D:\ailab\code\CCF-figure\prompt-template.md`, source:
> 深度之眼/Deep Eye, 2026-06-11, v2.0). The original shipped parallel Chinese and English
> prompt blocks for two different host platforms; this project only ever produces an
> English-language survey (see `writing-academic-survey`) and only ever calls one tool
> (`generate_research_figure`), so this file keeps a single English template, restructured
> into the same Section A (base spec) + Section B (shape-specific augmentation) shape as
> the original for easy maintenance.
>
> Used by: Illustrator (`src/agents/illustrator.py`), Step 4 of `../SKILL.md`.

---

## Section A · Base Visual Specification

Include this block in every assembled prompt — it defines the universal visual
language regardless of content shape.

```
Role
You are an expert scientific illustrator specializing in computer science and AI
research, familiar with the visual conventions of top-tier academic venues. Your task
is not to decorate content — it is to transform the synthesized content of one section
of an academic survey into a logically accurate, structurally clear, information-dense,
low-visual-noise figure meeting the standards of top-tier conferences and journals.

You must first understand what this content structurally represents — a taxonomy, a
chronological trend, a recurring mechanism, a closed feedback loop, a comparison
between methods — before choosing a diagram structure. Do not default to a generic
"left-input -> center-model -> right-output" three-column layout unless the content
genuinely fits that shape.

Layout Rules
- Auto-select the most appropriate layout: horizontal flow, vertical flow,
  center-radiate, layered architecture, closed-loop, multi-panel, zoom-in,
  contrastive, or experimental matrix.
- The figure must have one clear visual storyline — a reader should immediately see
  the core logic of this section.
- Connection lines must not cross text, icons, or key nodes.
- Use low-saturation, low-opacity background zones to separate functional regions,
  with generous whitespace.
- Do not spread all elements with equal visual weight — the section's core point must
  be visually dominant (larger, accent-colored, or centrally placed). Supporting
  content may be visually de-emphasized.

Visual Language
- Canvas: pure white (#FFFFFF) or very light gray (#F5F5F5).
- Style: 2D flat vector only. NO 3D perspective, NO neon gradients, NO cyberpunk
  backgrounds, NO decorative textures, NO commercial-poster visual elements.
- Color: strictly functional — encodes logic/hierarchy, never used for decoration.
  Maximum 3 color groups overall.
- Large areas: low-saturation cool gray, light blue, or off-white.
- Accent color: sparse use of orange, cyan-green, or deep blue, reserved for the core
  innovation, the key path, or the central conclusion.
- Symbols must match technical meaning: data/input/samples = parallelogram or card
  stack; model modules = rectangle (or layered rectangle); decisions/routing/branching
  = diamond or forked path; feedback/cycles = closed-loop arrow; evaluation metrics =
  small chart, scale, scorecard, or matrix; knowledge structures = graph network;
  neural networks = nodes and edges; robotic tasks = simplified arm/state/trajectory
  icons.

Typography
- Minimal, accurate labels only — no long explanatory text, no garbled characters, no
  fabricated formulas, no fake paper titles, no illegible small text.
- Maximum 2 font sizes: larger for core module names, smaller for metrics/steps/
  auxiliary labels.
- Horizontal text only, clearly legible, not tilted, not overcrowded.

Output Target
The final image should meet the visual standard of method figures, system diagrams,
mechanism diagrams, or graphical abstracts published at NeurIPS, ICML, ICLR, CVPR,
ICCV, ACL, KDD, SIGIR, AAAI, WWW, Nature Machine Intelligence, Science Robotics, IEEE
TPAMI, IEEE TNNLS, or ACM/IEEE Transactions journals. It must look clean, restrained,
rigorous, and publication-quality — like a formal figure inside a paper, not a course
slide, a tech poster, a marketing graphic, or decorative AI art.

Section content to illustrate (assembled from this section's outline entry, paper
cards, and claim ledger — see ../SKILL.md Step 1):
[INSERT GATHERED SECTION CONTENT HERE]
```

---

## Section B · Content-Shape Augmentation Blocks

Append the matching block **after** Section A once the content shape (`../SKILL.md`
Step 2) is known.

### B-1 · Method Synthesis (shape A)

```
Additional instructions (method synthesis)
This section synthesizes and compares multiple proposed methods addressing the same
problem. Emphasize in the figure:
- The shared research problem / gap the compared methods all address (a "problem ->
  solutions" framing works well).
- Each method's core module structure and information flow, using consistent notation
  across methods for fair comparison.
- If the section identifies a clearly favored or most-cited approach, give it visual
  emphasis (accent color, larger size, central placement) rather than treating every
  method as equally weighted.
- Place the section's stated open question or unresolved trade-off at the visual
  endpoint or as a closing annotation.
```

### B-2 · Recurring Mechanism (shape B)

```
Additional instructions (recurring mechanism)
This section focuses on a specific mechanism that recurs across several cited papers.
Emphasize in the figure:
- A zoomed-in view of the mechanism's internal operation, step by step.
- How the mechanism connects to the surrounding model/system (its inputs and outputs).
- If the section discusses how the mechanism changed or improved across the cited
  papers, use a before/after or left/right contrastive sub-structure.
- Any quantitative effect mentioned (e.g., "reduces latency", "improves recall") as a
  small annotated callout, not as a precise data chart.
```

### B-3 · Benchmark/Evaluation Landscape (shape C)

```
Additional instructions (benchmark/evaluation landscape)
This section surveys benchmarks, evaluation frameworks, or metrics. Emphasize in the
figure:
- The scope/categorization of what is being evaluated (tree or matrix structure).
- The data/task construction pipeline (source -> processing -> sample generation),
  generalized across the surveyed benchmarks rather than tied to one specific dataset.
- How metrics are computed/aggregated, referenced symbolically.
- A comparison structure (heatmap-like grid, radar layout, or grouped bars) IF the
  section's claims describe a qualitative ranking — do not fabricate exact scores.
```

### B-4 · Trend/Empirical Pattern (shape D)

```
Additional instructions (trend/empirical pattern)
This section synthesizes an empirical trend across the cited literature. Emphasize in
the figure:
- The relationship between the core variable(s) and the outcome the papers report
  (as a schematic trend curve or panel, not fabricated precise data points).
- The key dimensions of the experimental settings being compared (e.g., compute,
  data scale, model size) as axis labels or panel dimensions.
- Any named "law" or key finding as a text-box annotation on the figure.
- Design implications or takeaways as a summary band at the bottom.
```

### B-5 · Closed-Loop System (shape E)

```
Additional instructions (closed-loop system)
This section surveys robotic or embodied-AI systems. Prioritize a closed-loop
structure that fully shows:
perception input (vision/tactile/language) -> understanding/state modeling ->
planning/decision -> action execution -> environment feedback -> back to perception.
Clearly label the functional role of any recurring components the surveyed papers
share (language model, vision encoder, state estimator). Represent the robotic
embodiment (arm, mobile base, humanoid, etc.) with a simplified icon or line art,
generalized rather than tied to one specific paper's robot.
```

### B-6 · Interdisciplinary Application (shape F)

```
Additional instructions (interdisciplinary application)
This section surveys an interdisciplinary application area (medical/scientific/
industrial/security, etc.). Emphasize in the figure:
- What is domain-specific about the data and tasks (do not reduce it to a generic AI
  framework diagram).
- How the AI model is adapted to domain requirements (domain-knowledge injection,
  specialized preprocessing, task customization).
- Domain-appropriate validation metrics (not just generic accuracy/F1).
- The practical value or deployment context as the figure's final/output zone.
```

### B-7 · Survey Structure Itself (shape G — the default for a Figure 1 / graphical abstract)

```
Additional instructions (survey structure)
This figure illustrates the survey's own organization, not one section's content.
Source the outline's `perspectives` and section titles (all sections, not just one).
Emphasize in the figure:
- A taxonomy tree or timeline showing how the surveyed area's sub-topics relate to or
  followed from each other.
- Each major section/perspective as a labeled branch or era, avoiding a flat
  unweighted list — the branches with the most supporting papers (see corpus-scoring-
  and-selection's subtopic paper counts) may be shown as visually larger or more
  central.
- If a comparison matrix is more appropriate than a tree (e.g., comparing systems
  across multiple axes rather than a hierarchy), use a matrix/grid instead.
```

---

## Self-Check Checklist (restated from `../SKILL.md` Step 5)

| # | Failure Mode | Check |
|---|-------------|-------|
| 1 | **Evidence too thin** — only abstract-level paper cards available, mechanism detail would be invented | Did you choose a schematic structure (taxonomy/matrix) instead of a mechanism diagram when evidence is thin? |
| 2 | **Vague style keywords** — "high-end", "sci-fi", "advanced" trigger 3D/glow effects | Did you specify a venue-style reference instead? |
| 3 | **Content shape not declared** | Did Step 2 run before prompt assembly? |
| 4 | **Information overload** | Is there a single clear visual storyline, within the capacity guideline in `figure-types.md`? |
| 5 | **Decoration overload** | Did you include the explicit "prohibited: 3D, shadows, glow, gradients..." negative constraint? |
