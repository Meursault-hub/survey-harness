---
name: capability-gap-reporting
description: Use at the end of a run (Stage 6, Reporting) to turn eval_log.jsonl / report.json's quantitative measurements into the qualitative "Intern-S2-Preview capability gaps and improvement suggestions" analysis required by the competition's submission form. Also usable directly by a human reading the analyzer's output, not only by an agent call. Not for describing this harness's own engineering choices as if they were model limitations — the skill's core job is separating what is actually attributable to Intern-S2-Preview from what is a harness/tooling design tradeoff.
source: failure categorization adapted from MAST (Cemri et al., "Why Do Multi-Agent LLM Systems Fail?", arXiv:2503.13657 — a 3-category, 14-mode taxonomy for multi-agent LLM system failures, built from 1,600+ annotated execution traces), the role-decomposition idea (extract stated issues, analyze methodological gaps, adopt a critical reviewer stance, contextualize against related work) from LimAgents (Al Azher et al., "Multi-Agent LLMs for Generating Research Limitations", arXiv:2601.11578), and general root-cause-analysis practice for AI failure reporting (proximate vs. systemic cause, evidence-specific claims over vague caveats). See 设计框架.md §8, §9, §14.1, §19.
---

# Capability Gap Reporting

Loaded by: whoever drafts the competition's capability-gap submission (a human
following this SOP directly, or an automated pass via
`scripts/draft_capability_gap_report.py` using the same system/task prompt as every
other role — see `prompt设计.md`). Reads `eval_log.jsonl`, `report.json`,
`STATE.md`/`LESSONS.md`, and the pre-registered hypotheses already documented in
`资料.md` §2.4.

## Why this exists

`scripts/analyze_eval_log.py` produces numbers (tool success rates, retry counts,
latency, citation-utilization, etc.). The competition's deliverable #3 wants prose: a
specific, evidence-backed account of where Intern-S2-Preview falls short and what
would improve it. Turning numbers into that prose well — and only about the model, not
about our own architecture — has no existing SOP; this skill is it.

## The central design decision: three-way attribution

Not every issue observed while running this harness is Intern-S2-Preview's fault. Before
writing anything, classify every observed issue into exactly one of:

| Attribution | Meaning | Goes in the submission form? |
| --- | --- | --- |
| **(a) Model-attributable** | The behavior is a property of Intern-S2-Preview itself — it would recur with a different harness wrapped around the same model | **Yes** — this is the actual content of the deliverable |
| **(b) Harness-attributable** | The behavior follows from a design choice *we* made (e.g., capping revision rounds at 2, a conservative rate limit, a tool timeout) | No — note separately as "not a model limitation" if it's likely to be misread as one |
| **(c) External-tool-attributable** | The behavior comes from Sciverse/MinerU/gpt-image-2/network conditions, not the core model | No — but worth a one-line mention if it materially affected how much evidence Intern-S2 had to work with |

Getting this split right is the single most important thing this skill does — it is
what makes the analysis *fair to the model* (not padding the model's limitations list
with our own engineering tradeoffs) and *credible to reviewers* (a report that blames
the model for a harness-imposed timeout reads as sloppy).

## SOP

### Step 1 · Gather the evidence

Read, in order: `scripts/analyze_eval_log.py`'s output (tool success rates,
`invalid_arguments` rate, retry counts, latency/thinking-token share, 429 hit count,
citation-utilization rate, prompt-cache A/B comparison — 设计框架.md §9.1/§9.2),
`STATE.md`/`LESSONS.md` for any qualitative incidents recorded during the run, and the
pre-registered hypotheses in `资料.md` §2.4 (Preview instability, tool-calling format
risk, thinking-mode cost, CoT field-location uncertainty). You are looking for numbers
and specific incidents, not impressions.

### Step 2 · Classify each observed issue (adapted from MAST)

MAST's original taxonomy targets multi-agent-to-multi-agent communication failures;
this harness's roles hand off through files rather than free-form dialogue, so the
categories are adapted accordingly. Categorize every issue you found in Step 1 into
one of these three buckets, and tag its attribution (a/b/c above) at the same time:

1. **Model Behavior Gaps** (parallels MAST's "specification/system design" category,
   here narrowed to the model's own instruction-following and output behavior):
   malformed tool-call JSON, `finish_reason=="length"` truncation frequency, CoT
   landing in an unexpected field, ignoring an explicit instruction (e.g., producing
   process-narrative text `writing-academic-survey`'s content-separation rule
   forbids), latency/cost of `thinking_mode`, throughput ceiling from the rate limit.
   → Usually **(a) model-attributable**.
2. **Hand-off/Coordination Gaps** (parallels MAST's "inter-agent misalignment"):
   information from a `paper_card` not actually reflected in the citing section,
   terminology drift between independently-drafted sections, a claim-ledger entry that
   no longer matches the final prose after a revision round. → Often **(b)
   harness-attributable** (our file-based hand-off design), but check whether the root
   cause was actually the model failing to *use* information it was given correctly
   (then it's (a)) versus the harness failing to *give* it the right information (then
   it's (b)).
3. **Verification/Termination Gaps** (parallels MAST's "task verification"): Verifier
   missing a genuinely unsupported claim, being too strict/lenient, a revision loop
   hitting its round cap without converging, the LaTeX self-heal loop hitting its round
   cap. → Could be (a) (the model's judgment as Verifier was miscalibrated) or (b) (the
   round cap itself is a harness design choice) — look at *why* it didn't converge
   before assigning attribution.

### Step 3 · Root-cause each model-attributable (a) issue

For every issue tagged (a), write it up with four parts — do not skip any:

1. **Quantified observation**: a specific number from Step 1 (e.g., "invalid tool-call
   arguments occurred in 6 of 84 Researcher-stage tool calls, a 7.1% rate"), not "the
   model sometimes struggled with tool calls."
2. **Root-cause hypothesis, proximate vs. systemic**: the proximate cause is the
   immediate mechanism (e.g., "an unterminated `<tool_call>` tag when the reasoning
   trace ran long"); the systemic cause is the deeper reason (e.g., "Preview-stage
   tool-call fine-tuning appears less robust under long chain-of-thought than in the
   short-CoT case the docs' examples show"). State both when you can support them.
3. **How this harness mitigated it**: point to the specific §8/§17 defense that
   absorbed the issue (e.g., "the harness's corrective-retry loop caught and resolved
   all 6 cases within 2 retries") — this demonstrates the harness engineered around a
   real gap rather than merely being broken by it, which is itself worth stating.
4. **Concrete improvement suggestion**: something actionable and specific to Intern-S2-
   Preview (e.g., "a strict-JSON tool-call mode flag", "more SFT examples with long
   interleaved CoT before a tool call", "explicit documentation of which response field
   carries reasoning content"), not a generic "make the model better."

### Step 4 · Cross-check against pre-registered hypotheses

`资料.md` §2.4 documented several *predicted* weaknesses before the model was ever
called (from public docs/community reports, marked ⚠️ at the time). For each one,
mark it:

- **Confirmed** — Step 1's data matches the prediction, with the actual numbers.
- **Partially confirmed** — occurred, but at a different rate/severity or under
  different conditions than expected.
- **Not observed** — did not manifest in this harness's usage pattern; say so and
  hypothesize why (e.g., "our batching strategy for Tier A scoring may avoid the long-
  context condition where this was reported to occur").
- **New finding** — something Step 1 surfaced that wasn't in the original
  hypothesis list at all.

This "prediction vs. observation" framing is itself evidence of methodological rigor —
it shows the analysis wasn't written after the fact to match whatever happened, but
against pre-registered expectations.

### Step 5 · Write the submission-facing prose

Structure (adapt the exact section headers once the actual Feishu form fields are
visible — this is a generic structure, not the form's literal template):

1. **Summary** — one paragraph: what Intern-S2-Preview did well in this harness (do
   not skip strengths; MAST's own finding that failures are often systemic rather than
   pure model weakness is itself worth citing as context for why a well-engineered
   harness still surfaces some real gaps).
2. **Capability gaps** — one subsection per (a)-tagged issue from Step 3, each with its
   four parts.
3. **Prediction vs. observation** — the Step 4 table.
4. **Suggested improvements** — the Step 3.4 items, consolidated and prioritized by
   how much they blocked the harness (use eval_log's numbers to rank, not intuition).

### Step 6 · Final check before submitting

- [ ] Every capability-gap claim has a specific number or concrete example attached —
      no bare adjectives ("sometimes", "occasionally struggles").
- [ ] No harness-design choice (round caps, rate limits, timeouts) is described as if
      it were a model limitation.
- [ ] Every claim distinguishes proximate cause from systemic cause where both are
      known.
- [ ] The strengths in the Summary are not skipped — a report that is 100% complaints
      reads as unbalanced and undermines the credibility of the gaps that ARE real.
- [ ] The actual Feishu form's fields have been checked and this draft mapped onto them
      (this skill produces the analysis; a human still transcribes it into the form).

See `references/failure-taxonomy.md` for the full three-category breakdown with more
example issue write-ups.
