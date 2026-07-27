# Figure Types Reference

> Mapping of section-content-shape → diagram structures, with visual design notes and
> failure analysis. Adapted from CCF-figure (`D:\ailab\code\CCF-figure\figure-types.md`,
> source: 深度之眼/Deep Eye, 2026-06-11, v2.0) — reframed from "paper type" to "survey
> section content shape" (see `../SKILL.md` Step 2), tables and design rules otherwise
> preserved verbatim since they are platform- and paper-agnostic design knowledge.

---

## Section 1 · Content Shape × Diagram Structure Master Table

| Content Shape | Typical Signal in outline/claims | Primary Diagram | Secondary Options | Visual Focus |
|-----------|----------------|-----------------|-------------------|-------------|
| **A · Method synthesis** | Section compares multiple proposed models/frameworks/losses/training strategies for the same problem | Contrastive method diagram / Multi-panel composite | Method overview, Model architecture | Shared problem framing + differentiated solutions |
| **B · Recurring mechanism** | A specific sub-mechanism (attention, routing, retrieval strategy, gating) recurs across cited papers | Mechanism zoom-in diagram | Comparison diagram, Ablation-style matrix | How the mechanism works + its effect across papers |
| **C · Benchmark/evaluation landscape** | Section surveys datasets, evaluation suites, leaderboards | Evaluation pipeline / Data construction pipeline | Multi-panel comparison, Taxonomy tree | Task construction + metric aggregation across the surveyed work |
| **D · Trend/empirical pattern** | Section synthesizes a cross-paper trend (scaling behavior, compute budget, performance over time) | Experimental trend summary | Experimental matrix, Variable-relationship diagram | Variable relationships across the cited literature |
| **E · Closed-loop system** | Section covers embodied/robotic/agentic systems with perceive→plan→act→feedback | **Closed-loop feedback diagram** | System framework, State diagram | Full sensing→planning→acting→feedback cycle, generalized across the surveyed systems |
| **F · Interdisciplinary application** | Section covers domain-specific applications (medical AI, AI4Science, smart manufacturing, cybersecurity) | Cross-domain application framework | System architecture with domain labels | Domain data + AI model + task + validation, across the surveyed papers |
| **G · Survey structure itself** | Illustrating the survey's own taxonomy/chronology/overall comparison (Figure 1 / graphical abstract) | Taxonomy tree / Timeline / Comparison matrix | Multi-panel historical overview | Coverage breadth + classification logic of the whole survey |

---

## Section 2 · 11 Diagram Types — Design Specifications

### 1. Method Overview

**When to use**: A section needs to show a generalized pipeline shared across the
methods it discusses.

**Structure**: Multi-stage horizontal or vertical flow with labeled modules.

**Visual rules**:
- The section's most-emphasized approach (per its claims): accent-color background +
  larger text.
- Supporting/contrasted approaches: neutral gray background.
- Arrows: directional, labeled with data type/format where useful.
- Avoid giving every approach equal visual weight if the section's claims clearly rank
  or emphasize one.

---

### 2. System Framework

**When to use**: The section discusses end-to-end systems with multiple distinct
components (e.g., a family of RAG or multi-agent architectures).

**Structure**: Layered or hierarchical blocks showing component relationships.

**Visual rules**:
- Group components by function with subtle background zones.
- Interface/API boundaries shown as dashed lines or connectors.
- Data storage shown as cylinder or stacked card symbols.

---

### 3. Model Architecture

**When to use**: The section's cited papers share a comparable internal architecture
worth diagramming generically (e.g., a family of transformer variants).

**Structure**: Layer-by-layer vertical or modular block diagram.

**Visual rules**:
- Encoders, decoders, attention heads shown as labeled blocks.
- Skip connections/residuals shown as bypass arrows.
- Dimensionality labels optional but encouraged.

---

### 4. Mechanism Diagram (content shape B)

**When to use**: A specific sub-mechanism recurring across multiple cited papers is
this section's focus.

**Structure**: Zoom-in on the mechanism, showing its internal operation step-by-step,
generalized rather than tied to one paper's exact notation.

**Visual rules**:
- Use a "magnifying glass" visual metaphor for zoom-in context.
- Show the mechanism's input/output interface with the broader model.
- Represent operations (softmax, cross-attention, routing) symbolically, not as
  formulas.

---

### 5. Closed-Loop Feedback Diagram (content shape E)

**When to use**: Embodied AI, robotics, RLHF, active learning — any section surveying
systems with cyclical feedback.

**Structure**: Circular/elliptical flow: Perceive → Understand → Plan → Act →
Observe → repeat.

**Visual rules**:
- **Mandatory closed-loop arrow** — the cycle must visually close.
- Environment/world shown as a distinct external element.
- Agent/robot shown as a central entity or icon.
- Each loop phase labeled and color-coded.

---

### 6. Multi-Panel Composite

**When to use**: The section synthesizes multiple distinct sub-contributions,
modalities, or comparison axes across its cited papers.

**Structure**: 2×2, 3×1, or asymmetric panel grid.

**Visual rules**:
- Each panel labeled (a), (b), (c)...
- Shared color palette and font size across panels.
- Thin borders or background zones to separate panels without heavy frames.
- One panel visually dominant if the section has a primary emphasis.

---

### 7. Experimental Trend Summary (content shape D)

**When to use**: The section synthesizes a scaling/empirical trend across the
literature it cites.

**Structure**: Trend line panels, scatter plots, or annotated curves — schematic,
representing the *shape* of the trend the cited papers collectively describe, not
fabricated exact data points.

**Visual rules**:
- Axes clearly labeled with units.
- Key inflection points annotated with callout boxes.
- Multiple curves: distinct line styles AND colors.
- A one-line summary conclusion as a text box or banner at the bottom.
- **Do not invent precise numeric values** — this is schematic, not a data chart (see
  `../SKILL.md` "What this skill is NOT for").

---

### 8. Evaluation Pipeline (content shape C)

**When to use**: The section surveys benchmark/evaluation-framework literature.

**Structure**: Sequential pipeline from raw data to final metrics/leaderboard,
generalized across the surveyed benchmarks.

**Visual rules**:
- Data source → preprocessing → task construction → model input → model output →
  metric computation → result aggregation.
- Metric formulas referenced symbolically, not typed out in full.

---

### 9. Contrastive Method Diagram (content shape A)

**When to use**: The section explicitly contrasts a family of proposed methods against
each other or against an earlier baseline paradigm.

**Structure**: Left (earlier approach) vs. Right (later approach), or Top vs. Bottom.

**Visual rules**:
- Consistent module notation across both sides for a fair comparison.
- Improvements highlighted with accent color, not by making the earlier approach look
  "wrong" — it was appropriate for its time.

---

### 10. Data Construction Pipeline

**When to use**: The section surveys dataset/data-centric-AI literature.

**Structure**: Source → Collection/Crawling → Filtering → Annotation → Quality
Control → Final Dataset(s), generalized across the surveyed datasets.

**Visual rules**:
- Filtering criteria shown as diamond decision nodes.
- Human annotation shown as person icons.

---

### 11. Cross-Disciplinary Application Framework (content shape F)

**When to use**: The section surveys domain+AI intersections (medical AI, climate AI,
AI4Science, etc.).

**Structure**: Domain-specific data zone + AI model zone + specialized task zone +
impact/validation zone.

**Visual rules**:
- Domain data symbols reflect the specific field (MRI scans, molecular graphs, sensor
  readings).
- Validation shown with domain-appropriate metrics, not just generic accuracy/F1.

---

## Section 3 · Five Common Failure Modes

> Adapted from the original CCF-figure analysis; failure 1 and the quick-start
> diagnosis are reframed for this project's automated (non-interactive) pipeline.

### Failure 1 · Evidence Too Thin (was: "Abstract-Only Input")

**Problem**: If every `paper_card` feeding this figure is Tier A / `evidence_level:
abstract_only` (§18.1 — abstract-level evidence only, no full-text detail), the
mechanism/architecture detail available is genuinely limited. Forcing a
mechanism-accurate diagram from abstract-only evidence produces random boxes connected
by arrows with no real logical basis.

**Fix**: When evidence is thin, deliberately choose a *more schematic* structure (e.g.,
Taxonomy Tree or Comparison Matrix, which only need category-level information) rather
than a Mechanism Diagram (which needs step-by-step internal detail). Do not invent
mechanism steps that aren't supported by the paper cards or claims.

### Failure 2 · Vague Style Keywords

**Problem**: Words like "high-end", "sci-fi feel", "advanced look" push the model
toward 3D renders, glowing lights, and cyberpunk backgrounds — the opposite of academic
quality.

**Fix**: Replace vague style words with specific venue/format references:
- ❌ "make it look high-end and technological"
- ✅ "IEEE TPAMI-style mechanism diagram: flat vector, white background, clean lines"
- ✅ "NeurIPS-quality method overview: 2D, functional color only, no decoration"

### Failure 3 · Content Shape Not Declared

**Problem**: Method-synthesis sections, benchmark-landscape sections, and
closed-loop-system sections have fundamentally different visual logic. Skipping Step 2
(`../SKILL.md`) makes the model default to a generic "left→center→right" flow, which is
wrong for most content shapes.

**Fix**: Always declare the content shape before assembling the prompt, and use the
matching Section B block from `prompt-template.md`.

### Failure 4 · Information Overload

**Problem**: More elements ≠ higher quality. Top-venue figures are information-dense
with a **clear visual storyline**, not cluttered.

**Fix**: Ask "what is the one thing this figure must communicate about this section?"
Structure the visual around that single thread; demote supporting content to smaller
elements; move supplementary detail to the caption.

**Capacity guideline**:
| Figure size | Max primary modules | Max arrows |
|------------|--------------------|-----------|
| Single column | 5–7 | 6–10 |
| Full-page | 8–12 | 12–18 |

### Failure 5 · Decoration Overload

**Problem**: Academic figures signal quality through order and restraint, not
gradients, shadows, glows, or textures.

**Fix**: Enforce the flat-vector specification explicitly in the assembled prompt:
```
Prohibited: 3D perspective, drop shadows, glow effects, gradient backgrounds,
neon colors, texture fills, commercial poster visual elements.
```

---

## Section 4 · Quick Diagnosis Flowchart (reframed for the automated pipeline)

```
Illustrator picks a section (needs_figure=true, or Verifier's figure-count gate)
         │
         ▼
Is the section's evidence Tier A / abstract-only only?
    YES → prefer a schematic structure (Taxonomy/Comparison Matrix), skip Mechanism Diagram
    NO  ▼
         │
Classify content shape (A–G, Section 1)
         │
         ▼
Select diagram structure from column 3
         │
         ▼
Assemble prompt: Section A (base spec) + Section B (shape augment) + section content
         │
         ▼
Call generate_research_figure (gpt-image-2) — one deterministic tool call
         │
         ▼
Run five-failure self-check (this section)
         │
         ▼
Does result pass visual spec?
    NO → identify failure mode → revise prompt (max 3 rounds, ../SKILL.md Step 6)
    YES → register figure_path in outline.json, hand off to Editor (Stage 5b)
