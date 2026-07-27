# Failure Taxonomy Reference (adapted from MAST)

Supporting reference for `../SKILL.md` Step 2. MAST (Cemri et al., arXiv:2503.13657)
built its 3-category, 14-mode taxonomy from 1,600+ annotated multi-agent execution
traces across 7 frameworks, with high inter-annotator agreement (κ = 0.88), and found
that a large share of failures were systemic (specification/coordination issues) rather
than pure model weakness — i.e., "improvements in base model capabilities will be
insufficient to address the full taxonomy" on their data. That finding is exactly why
the three-way attribution in `../SKILL.md` matters: some of what looks like a "failure"
in our own logs will turn out to be a coordination/harness issue, not a genuine
Intern-S2-Preview capability gap.

## Category 1 — Model Behavior Gaps (usually attribution (a))

| Observed pattern in our logs | Example write-up |
| --- | --- |
| Malformed `tool_calls` JSON arguments | "6/84 (7.1%) Researcher-stage tool calls had unparseable JSON arguments; all 6 self-corrected within the 3-retry cap (§2.2). Proximate cause: Qwen3-Coder-style nested-XML tool-call format occasionally emitted with an unterminated tag. Systemic cause: preview-stage tool-calling fine-tuning appears less robust under long interleaved chain-of-thought." |
| `finish_reason == "length"` truncation | "Writer-stage calls hit the length limit in 3/62 (4.8%) of section drafts, concentrated in sections with >12 assigned papers. Suggests the practical usable output length under `thinking_mode` is shorter than the nominal 32K max_tokens budget once reasoning tokens are counted against it." |
| CoT/reasoning field location | "Reasoning content appeared in `message.content` wrapped in `<think>` tags in all 40 sampled calls, never in a separate `reasoning_content` field — contradicts the ambiguity flagged in 资料.md §2.4; documentation should state this explicitly rather than requiring empirical discovery." |
| Instruction-following slippage on the content-separation rule | "2/58 (3.4%) drafted sections included a process-narrative phrase ('based on the retrieved literature...') despite the constitution and writing-academic-survey skill both forbidding it; both were caught by survey-validation-gates' Gate 6 keyword scan before reaching the final manuscript." |
| Rate-limit-driven throughput ceiling | "The 25 rpm token bucket (§8) was the binding constraint for 71% of total wall-clock time during Corpus Builder + Researcher stages — not model latency itself. This reflects the account-level rate limit, but the underlying driver (why the limit binds this early) is `thinking_mode`'s per-call token cost, which is a property of the model's default reasoning behavior." |

## Category 2 — Hand-off/Coordination Gaps (mixed attribution, check root cause)

| Observed pattern | How to decide attribution |
| --- | --- |
| A `paper_card`'s `key_findings` field wasn't reflected in the section that cited it | If the paper_card content was accurate and complete but Writer's section simply didn't use it well → **(a)**, a synthesis/attention gap in the model. If the paper_card itself was thin (e.g., Tier A abstract-only with weak extraction) → **(b)**, a consequence of our two-tier evidence-depth design (§18.1) trading off depth for scale, not a model failure. |
| Terminology drift between sections (e.g., "RAG" vs. "retrieval-augmented generation" used inconsistently) | Usually **(a)** if within one section drafted by one call; **(b)**-leaning if it's cross-section, since each section is drafted in an independently reset context by design (§5.4) specifically to control token growth — some cross-section consistency cost is an accepted trade-off of that design, not a defect to blame on the model. |
| Claim-ledger entry no longer matching the prose after a revision round | Check whether Writer updated the claim ledger when it revised the text (if it forgot → **(a)**, an instruction-following gap) or whether the harness's revision-loop code never re-ran the claim-ledger write step for a partial edit (→ **(b)**, an orchestration bug). |

## Category 3 — Verification/Termination Gaps (mixed attribution, check root cause)

| Observed pattern | How to decide attribution |
| --- | --- |
| Verifier missed a genuinely unsupported claim | If the claim-support judgment (`verifier_claim_system.md`) had the right evidence in front of it and still judged wrong → **(a)**, a calibration gap in the model's judgment-as-a-reviewer capability. |
| Verifier flagged too many false positives, causing excess revision rounds | Could be **(a)** (overly conservative judgment) or **(b)** (the cheap keyword-overlap pre-filter that escalates to a model call, `survey-validation-gates` Gate 3, was too aggressive about what counts as "suspicious") — check which stage actually produced the false positive. |
| A section hit the 2-round revision cap without converging | **(b)** by default — the cap itself is a harness time-budget decision (§3.2 Stage 4) — unless the same specific issue reappeared unfixed across both rounds despite clear feedback, in which case also note **(a)**: the model didn't act on the specific revision instruction it was given. |
| LaTeX self-heal hit its 5-round cap | Almost always **(b)** (`acmart`'s own constraints) or **(c)** (a Sciverse/MinerU-sourced special character the BibTeX generator didn't escape) — rarely a genuine Intern-S2 limitation, since this task is narrow structured-patch generation; if it IS attributable to the model, it is likely because the model proposed a patch that violated the "never touch acmart.cls" hard constraint, which is worth flagging as a real instruction-following gap.

## Template for one full gap write-up (Step 3 of `../SKILL.md`)

```
### Gap: <short name>

**Observation**: <number> out of <total> <event type> exhibited <behavior> (<rate>%).

**Root cause — proximate**: <the immediate mechanism>.
**Root cause — systemic** (if known): <the deeper reason>.

**Harness mitigation**: <what §8/§17 defense absorbed this, and how effectively>.

**Suggested improvement**: <specific, actionable, about the model itself>.

**Prediction status** (vs. 资料.md §2.4): Confirmed | Partially confirmed | Not observed | New finding.
```
