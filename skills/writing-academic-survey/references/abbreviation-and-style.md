# Abbreviation and Style Conventions

## Abbreviations

On first occurrence of a domain-specific term, write it as `Full Name (Abbreviation)`;
use the abbreviation alone thereafter. Example: "Retrieval-Augmented Generation (RAG)",
then "RAG" for the rest of the document.

Very common, field-independent abbreviations may be used directly without expansion:
AI, API, LLM, PDF, DOI, URL, and similarly ubiquitous terms. When in doubt, expand once.

## Abstract format

Single paragraph, 200-250 words, structured as: background -> key
findings/trends -> open challenges -> outlook. Must not mention the generation process
(see the content-separation rule in `../SKILL.md`) — no "this survey is based on N
papers" framing.

## Content-separation quick check (before finalizing a section)

Scan for these phrases and rewrite if found — they are process narrative, not scholarship:

- "this survey is based on / drew from N papers"
- "after deduplication, M papers remained"
- "we ultimately selected/retained K papers"
- "methodologically, this review follows a search -> dedup -> score -> select -> write
  pipeline"
- any mention of "retrieval", "deduplication", "relevance scoring", "selection quota",
  or "word budget" as a meta-operation on the corpus, rather than as a domain concept
  being discussed

If the survey's topic happens to genuinely be about search/retrieval/deduplication as a
research area (e.g., a survey *about* literature-search systems), this rule still
applies to *this document's own* process — it does not prohibit discussing those
concepts as the subject matter of the survey itself.
