---
name: pdf-parsing-playbook
description: Use when a Sciverse full-text lookup returns 404/CONTENT_NOT_FOUND (or the paper only has a PDF URL) and the paper has been promoted to Tier B deep-dive during Researcher stage. Covers MinerU's async submit/poll/download flow, the two submission paths, and how to extract a clean section tree from its structured output without hard-coding file names.
---

# PDF Parsing Playbook (MinerU)

Loaded by: Researcher agent, Tier B fallback path only (设计框架.md §18.1). Most of the
~100-150 selected references never reach this skill — Tier A abstract-level scoring
covers them without touching MinerU at all.

## When to use this instead of Sciverse full text

Only after `read_paper_fulltext` returns `NO_FULLTEXT_AVAILABLE` **and** the paper has
a resolvable PDF URL **and** it is one of the Tier B papers Corpus Builder promoted for
deep reading (score >= `tier_b_promotion_min_score` in `config/scale_tiers.yaml`).
Do not routinely run every candidate paper through MinerU — it is slower and counts
against a daily page quota.

## Submission — pick the right path

**Path A — remote URL already public (cheapest):**
```
POST /api/v4/extract/task/batch
{"files":[{"url":"https://.../paper.pdf","data_id":"paper-001"}],
 "enable_formula": true, "enable_table": true, "language": "en", "model_version": "vlm"}
-> {"code":0,"data":{"batch_id":"..."}}
```
Always set `data_id` to the paper's bibkey — it is echoed back in results and is how you
match a completed task to a `paper_card`.

**Path B — local file (upload first):**
```
POST /api/v4/file-urls/batch   # request an upload URL
PUT  <returned file_urls[0]>   --data-binary @paper.pdf
```
Two traps: (1) the PUT request must **not** set a `Content-Type` header or the upload
signature check fails; (2) the returned upload URL is valid for 24 hours only. Once the
PUT completes, the extraction task is created automatically — do not call a separate
"submit parse" endpoint.

Prefer Path A when the PDF is already at a public URL reachable from mineru.net;
overseas URLs (GitHub/AWS-hosted) can be slow to fetch, so for a large batch, uploading
locally (Path B) is often more reliable.

## Polling

```
GET /api/v4/extract-results/batch/{batch_id}
```
`state`: `running` (check `extract_progress`) / `done` (`full_zip_url` present) /
`failed` (`err_msg` present). Poll on a backoff schedule; if the total wait exceeds the
configured budget (`config/tool_permissions.yaml: parse_pdf.poll_budget_seconds`, default
180s), return the `task_id` to the caller instead of blocking the agent loop — a
separate `check_pdf_task` call can resume later.

## Extracting a usable section tree

After downloading and unzipping `full_zip_url`:

- **Never hard-code file names** — the archive prefixes them per run. Glob for
  `*.md` (feed this to the model as the paper's readable text) and
  `*content_list.json` (the structured block array).
- `content_list.json` is a flat, reading-order array of blocks. Each block has
  `type` (`text` / `image` / `table` / `equation`), and headings are **not** a distinct
  type — a heading is `type: "text"` with a `text_level` (1 = top-level section).
  Rebuild the section tree from `text_level`, don't rely on Markdown `#` parsing alone.
- Filter out `page_number` / running-header / running-footer noise blocks before
  feeding text to the model — they add tokens with zero content value.
- Keep table content as the provided `table_body` HTML and equations as their LaTeX —
  do not re-OCR or re-derive them.
- Tag every extracted block with `data_id` (the bibkey) so it can be joined back to the
  right `paper_card`.

## Parameters worth setting explicitly

`language: "en"` for English papers (default is `ch`), `enable_formula: true`,
`enable_table: true`, `model_version: "vlm"` (higher accuracy, recommended for papers
over the faster `pipeline` mode), `page_range` if you only need e.g. the first 10 pages
of a very long report.
