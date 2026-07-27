# Citation Distribution and Placement Discipline

Full version of the hard rule summarized in `../SKILL.md`. Adapted from
systematic-literature-review's citation-distribution validator concept
(`validate_citation_distribution.py`) — our project does not yet have that script
implemented (see `survey-validation-gates` skill, which owns this check at Verifier
time), but the writing-time discipline below is what keeps the check passing.

## Rhythm: cite as you go, not at the end

1. State a claim.
2. Cite it immediately with `\cite{key}`.
3. Move to the next claim.
4. Cite again.

Never write a full paragraph and then tack every citation onto its last sentence.

## The three citation shapes, and their target proportions

### Single citation (~70% of all citations) — the default

Use whenever a specific method, result, number, or claim is attributable to one paper:

- `"Zhang et al. used a ResNet-50 backbone and achieved 95% accuracy \cite{Zhang2020}."`
- Paper-by-paper comparison: `"ResNet performed strongly \cite{He2016}. DenseNet later
  improved on this \cite{Huang2017}."`
- Citing a core idea or theoretical claim: `"Attention mechanisms let the model focus
  on the most relevant regions \cite{Wang2021}."`

### Grouped citation (~25%) — comparative or complementary evidence only

Only when comparing parallel studies **and** each paper's differentiated contribution
is spelled out:

- `"Method A outperforms Method B on X \cite{Paper1,Paper2}, where Paper1 uses ... and
  Paper2 uses ..."`

### End-of-paragraph summary citation (<20%) — closing generalization only

Acceptable only when the paragraph body has already cited its individual pieces of
evidence and this is a genuine wrap-up, not a substitute for doing the individual work.

## Forbidden patterns

1. **"Further reading" / "see also" dumps** — `"Further reading: \cite{...}"` or
   `"Related work: \cite{...}"` with no stated contribution. These add nothing for the
   reader and exist purely to pad citation count.
2. **Vague citation stacking** — `"Many studies have shown \cite{a,b,c}"` when a, b, c
   were never individually cited beforehand. The reader cannot tell which paper
   supports which part of the claim.
3. **Padding for its own sake** — adding transition filler or forcing a citation to a
   low-relevance paper just to "use up" the selected corpus. If the well-supported
   claims are already covered, it is fine to leave a marginal paper uncited — quality of
   evidence matters more than reference count.
4. Any single `\cite{...}` call with more than ~6 keys, except a genuine closing
   summary after the paragraph has already cited individually.

## When a citation feels underused

If a paper's `word_budget.csv` allocation doesn't seem to justify standing on its own:
group it with a closely related paper (with differentiated attribution, per the grouped
pattern above) rather than either forcing an artificial standalone sentence or silently
dropping it. If it truly doesn't fit anywhere, that is a legitimate signal to flag back
to Corpus Builder rather than to pad the text.
