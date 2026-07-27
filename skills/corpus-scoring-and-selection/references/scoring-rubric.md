# Relevance Scoring Rubric (1-10 scale)

Generalized from systematic-literature-review's task/method/modality rubric (see
`../SKILL.md` frontmatter) into domain-agnostic dimensions, since this harness does not
assume a fixed field (it may be asked to survey anything from ML systems to biomedicine).

| Score band | Label | Criteria |
| --- | --- | --- |
| 9-10 | Perfect match | Same research question **and** same methodological approach **and** same evidence type as this survey's core focus. |
| 7-8 | Highly relevant | Same research question, methodology or evidence type differs somewhat. |
| 5-6 | Moderately relevant | Same broad area, but research question, methodology, or evidence type diverges meaningfully. |
| 3-4 | Weakly relevant | Only a partial conceptual or technical overlap. |
| 1-2 | Barely relevant | Background-level association only. |

## Scoring dimensions (score holistically, but check all four)

1. **Research-question match** — does the paper address the same or a closely related
   question as the survey's focus?
2. **Methodological match** — is the approach (empirical study, system/algorithm,
   theoretical analysis, benchmark, meta-analysis...) comparable to what this survey is
   organized around?
3. **Evidence-type match** — quantitative results, qualitative analysis, a proposed
   system, a position/opinion piece — does the evidence type fit what a given section
   needs?
4. **Argumentative value** — even a tangential paper can score higher than its topical
   distance suggests if it is exactly what a specific claim in the outline needs to cite
   (e.g., the one paper that reports a concrete failure rate, or the first paper to
   name a phenomenon).

## Subtopic assignment

- Only assign a `subtopic` to papers scoring >= 5 (see main SKILL.md Step 2) — do not
  let weak matches dilute subtopic clusters.
- Merge over-fragmented subtopics: prefer 5-10 well-populated clusters (>= 8 papers
  each at the `comprehensive` tier) over 15+ thin ones.

## Distribution sanity check (re-stated from main SKILL.md)

High (8-10): 20-40% · Medium (5-7): 40-60% · Low (1-4): 10-30%. A distribution that
violates this by a wide margin usually means the rubric is being applied inconsistently
across batches — recalibrate against the "perfect match" example criteria above before
trusting the scores for selection.
