# MECE and Perspective-Discovery Checklist

Supporting reference for `../SKILL.md`. Two frameworks combine here: STORM's
perspective-discovery method (grounding structure in retrieved evidence) and the MECE
principle (Mutually Exclusive, Collectively Exhaustive — originating with Barbara
Minto's work at McKinsey, and the organizing principle behind the "issue tree"
technique used to decompose complex problems into non-overlapping, complete parts).

## The MECE Checklist

Run this against the draft outline from `../SKILL.md` Step 4, before Step 5.

### Mutually Exclusive (no overlap)

- [ ] For every pair of sections, could most of the same 8-15 papers plausibly support
      both? If yes, they are not mutually exclusive — merge them or sharpen their
      distinct angle.
- [ ] Do two sections restate the same key finding from a different framing rather than
      covering genuinely different material?
- [ ] Is there a natural "two-part split" available (e.g., method-focused vs.
      application-focused) that would cleanly separate two currently-overlapping
      sections? MECE structures are often easiest to achieve via a two-part split, a
      process-step ordering (chronological/pipeline stages), or a formula-like
      decomposition (e.g., "coverage = breadth + depth") — reach for these shapes
      before inventing an ad hoc partition.

### Collectively Exhaustive (no gaps)

- [ ] Does every perspective identified in Step 1 map to at least one section?
- [ ] Does every question that passed the Step 3 grounding check have a home?
- [ ] If a topic naturally has a "long tail" of minor angles that don't deserve their
      own section, do they at least get folded into a closing "Open Challenges" /
      "Future Directions" section rather than silently dropped? An explicit "other/
      emerging directions" bucket is a legitimate MECE completion device — do not treat
      it as a cop-out, but also do not let it become a dumping ground for a perspective
      that actually deserved its own section.

### Practical calibration

Perfect MECE is rarely achievable under time pressure — aim for roughly 80% MECE (per
the source framework's own guidance) rather than iterating indefinitely. Three to five
first-level distinctions (perspectives) generating 7-10 sections (at the
`comprehensive` tier) is a reasonable target; more than that usually indicates
insufficiently merged, over-fragmented perspectives.

## Worked Example

**Topic**: "Retrieval-Augmented Generation for Scientific Literature"

**Step 1 — perspectives discovered** (from existing RAG surveys + individual papers'
framings): (a) retrieval strategy evolution (sparse → dense → hybrid), (b) evaluation
and benchmarking, (c) application to specific scientific domains, (d) reliability and
citation grounding, (e) system architectures (single-agent vs. multi-agent RAG).

**Step 2 — sample perspective-guided questions**:
- (a) "How have retrieval strategies evolved from sparse to hybrid methods, and what
  drove each transition?"
- (d) "What causes citation hallucination in RAG systems, and what mitigations exist?"

**Step 3 — grounding check**: (e) "system architectures" returns very few papers
specific to *scientific* RAG (most hits are general-purpose RAG systems) — flagged as
weakly grounded for this specific survey's scope.

**Step 4 — MECE pass**: (a) and (e) were found to overlap heavily (most retrieval-
strategy papers also describe a system architecture) — merged into a single section
"Retrieval Strategies and System Architectures". (c) was split in two because scientific
domains turned out to have genuinely disjoint literatures (biomedical vs. materials
science) with almost no shared citations — kept as two sections to satisfy Mutually
Exclusive rather than force one section to cover both shallowly.

**Result**: 6 sections (down from 5 raw perspectives, after one merge and one split),
matching the `comprehensive` tier's 7-10 target once Introduction/Discussion/Future
Directions/Conclusion are added around them.
