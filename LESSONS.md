# LESSONS.md

Empirical findings that change how the code is written — not a changelog, not a TODO
list. Each entry says what we assumed, what we found, and which file(s) that finding
governs. See 代码构建计划.md §0.3 for how this fits into the per-phase log convention,
and 设计框架.md §5.1 for this file's role as an L3 memory artifact.

---

## Phase 0 — Provider smoke tests (2026-07-05)

Ran `scripts/smoke_test_providers.py` against real keys in `.env` via the `ailab`
conda env. Raw artifacts: `runs/dev-phase0/*.json` + `runs/dev-phase0/gpt_image_test.png`.
All 5 checks passed (`phase0_log.json: success=true`).

### 1. Intern-S2 base URL: `chat.intern-ai.org.cn` works, no fallback needed

`https://chat.intern-ai.org.cn/api/v1/` (the `.env` default) answered on the first
try. `internlm.intern-ai.org.cn` was never exercised. `src/providers/intern_s2.py`
still carries the alternate-host retry (`build_alternate_intern_settings`) as a
defensive fallback in case the org's Intern key routes differently — harmless to
leave in, since it only fires on a connection failure, but do not treat
`internlm.intern-ai.org.cn` as separately verified.

### 2. CoT lands in `message.reasoning_content`, not a `<think>` tag in `content`

Confirmed directly in `runs/dev-phase0/intern_s2_raw_response.json`: the raw message
object has a populated `reasoning_content` field (full chain-of-thought text) and a
separate `content` field with only the final answer. `content` never contained a
`<think>` tag in either the plain-chat or tool-call test.

**Governs**: `src/core/agent_loop.py:extract_answer()` must read `message["content"]`
for the final answer and treat `message.get("reasoning_content")` as a distinct,
optional field (useful for eval_log's thinking-token accounting in Phase 13, not for
the answer itself). Do not write `<think>` tag-stripping logic — it would be dead
code against this account/model version.

### 3. `finish_reason="length"` at `max_tokens=512` — thinking_mode eats the budget

The basic-chat check used `max_tokens=512` and got cut off mid-sentence
(`finish_reason: "length"`), even though the prompt was just "AGI is?". Looking at
`usage`: `completion_tokens=512` (hit the cap exactly) split across a ~280-word
`reasoning_content` block plus a truncated `content` block — the reasoning text alone
consumed most of the 512-token budget.

**Governs**: every real call in `src/providers/intern_s2.py` / agent loop must use a
realistically large `max_tokens` (资料.md §2.1 already recommends 32768 — this is now
empirically confirmed necessary, not just a cautious default). A caller that sets
`max_tokens` low "to save cost" will silently get truncated `content` with no error,
only `finish_reason="length"` — `run_stage()` in Phase 1 must check for this and treat
it as a signal to retry with continuation (資料.md §2.4 point 3), not swallow it.

### 4. Tool-calling works cleanly; `content` is whitespace-only on a tool-call turn

`finish_reason="tool_calls"`, `tool_calls[0].function.arguments` was valid JSON
(`{"timezone": "Asia/Shanghai"}`) parsed with a plain `json.loads`. No malformed/partial
tool-call was seen in this single trial (資料.md §2.4's "unstable native format" risk
is about the underlying Qwen3-Coder XML the hosted API abstracts away — still worth
keeping the defensive retry in `agent_loop.py:safe_parse_tool_calls`, this single clean
trial does not disprove the risk, it just didn't surface it).

One incidental finding: on a tool-call turn, `message["content"]` was `"\n\n"`
(whitespace, not empty string / not null). `extract_answer()` / any "did the model
already answer" check must not treat a whitespace-only `content` as a real answer.

### 5. gpt-image-2 responds with `data[0].url`, NOT `data[0].b64_json`

`runs/dev-phase0/gpt_image_test_response_meta.json`: `field_used: "url"`. The response
also includes `quality`, `background`, `output_format` (all `"auto"`/`"png"` by
default) and a token-based `usage` block (`input_tokens`/`output_tokens`, with
`image_tokens` broken out) — useful later for Phase 13 cost accounting.

**Governs**: `src/tools/image_tools.py:generate_research_figure()` must download
`data[0]["url"]` (a second HTTP GET) rather than `base64.b64decode(data[0]["b64_json"])`.
This was previously an explicit "⚠️ unverified assumption" in that file's docstring —
now resolved; Phase 11 should implement against `url` and drop the `b64_json` branch
(kept as a defensive fallback in `scripts/smoke_test_providers.py`, harmless to leave
there, but the production tool should not silently guess between the two — pick `url`
first, fall back to `b64_json` only if `url` is absent).

### 6. Sciverse `/meta-catalog` and MinerU probe reconfirmed exactly as documented

No new findings beyond what 资料.md §4/§9 already recorded — `/meta-catalog` returned
the full field catalog (confirms `doc_id`/`unique_id`/`citation_count`/etc. field names
used throughout `src/tools/sciverse_tools.py`'s docstrings), and the MinerU probe
returned `HTTP 200` + business code `-60012 task not found or expire`, confirming auth
and routing are correct ahead of Phase 3's real parse calls.

---

## Phase 1 — Agent Loop kernel (2026-07-05)

Implemented `src/core/{tool_registry,rate_limiter,context_builder,agent_loop}.py` and
verified against both a scripted mock (`tests/test_agent_loop_calculator.py`, 3 cases,
all passing) and a real Intern-S2 call (`scripts/dev_phase1_run.py` ->
`runs/dev-phase1/agent_loop_transcript.json`) — the model correctly called
`add_numbers(a=17, b=25)` and reported "17 + 25 = 42" using the tool's result rather
than computing it itself.

### 1. Orphaned `tool_call` ids are invalid wire format — corrective retries must go through the `tool` role, not a bare `user` nudge

When a tool call's JSON arguments fail to parse, the naive fix is to append a `user`
message saying "please retry". But the assistant message with the malformed
`tool_calls` has already been appended to history — and a strict OpenAI-compatible
backend expects every `tool_call.id` an assistant message emits to be followed by a
matching `role: "tool"` message before the next request. Leaving it unresolved risks
the *next* API call being rejected outright, not just producing a bad answer.

**Fix applied**: `run_stage()`'s corrective-retry branch synthesizes a `tool`-role
error-envelope response for every `tool_call.id` in the malformed message (even though
we never actually dispatched it), THEN appends the plain-language `user` nudge. This
keeps the transcript API-valid at every step. See `tests/test_agent_loop_calculator.py
::test_corrective_retry_on_malformed_tool_call_json`, which specifically asserts both
`call_1` (malformed) and `call_2` (corrected) got their own tool-role response.

### 2. `reasoning_content` must never be replayed back into the messages list

Direct consequence of Phase 0 item 3 (thinking_mode's CoT can be hundreds of tokens).
If the assistant's raw response dict (including `reasoning_content`, `refusal`,
`annotations`, `audio`, `function_call`) were appended verbatim to `ctx.messages` and
resent on the next turn, every multi-turn tool loop would resend all prior turns'
entire chains-of-thought as part of the prompt — quadratic token growth for no benefit
(the model never needs to re-read its own past reasoning, only its past answers/tool
calls). `agent_loop.py:_assistant_message_for_history()` strips every response down to
`{role, content, tool_calls}` before it ever enters `ctx.messages`.

### 3. Loop-detection and corrective-retry counters must live on `StageContext`, not as local variables

`ctx.correction_count` (already part of the `StageContext` dataclass) is incremented
in place across turns, since a plain local variable would reset if `run_stage` were
ever refactored to resume a stage across process boundaries — keeping the counter on
`ctx` means the *context itself* records how much correction it took, which is a data
point Phase 13's eval_log will want per stage.

## Phase 2 — Memory layer (2026-07-05)

Implemented `src/memory/{outline_store,paper_card,claim_ledger,word_budget,state_log}.py`
and verified every read/write path round-trips via `scripts/dev_phase2_run.py` (all 9
checks passed on the first real run) plus a dedicated pytest file for the trickiest
piece, `tests/test_paper_card_roundtrip.py`.

### 1. `paper_cards/{bibkey}.md`'s body needed a strict, line-oriented layout, not free prose

设计框架.md §5.2's example body reads like natural prose ("### 核心问题\n..."). Rendering
it that way would make `read_paper_card()` an NLP problem instead of a parsing one. The
actual implementation uses a fixed layout instead — every field is `- Label: value` or a
`  - item [locator: ...]` bullet list, so the parser is a handful of regexes matched
against known headers, not prose extraction. This is a real design decision worth
protecting: if a future edit "prettifies" the body into looser Markdown, the parser
regexes in `_extract_field`/`_extract_bullet_list`/`_extract_locator_list` will start
silently returning `None`/`[]` instead of erroring — that's exactly why
`tests/test_paper_card_roundtrip.py` exists as a permanent regression guard, not just
the one-off `scripts/dev_phase2_run.py` check.

### 2. `PaperCard`'s optional-string fields need an explicit "(none reported)" sentinel, not just an absent line

An empty/missing line is ambiguous between "the model didn't extract this field" and "a
parsing bug ate the line". Rendering `None` explicitly as the literal text
`(none reported)` (rather than omitting the `- Label:` line entirely) makes both the
human-readability check (a reader immediately sees the field was considered and found
empty) and the round-trip parser (a fixed sentinel to match against) unambiguous.

### 3. `outline_store.py` validates required fields but never injects defaults

`save_outline`/`load_outline` raise on missing required fields rather than filling in
defaults (e.g. `revision_notes: []`), specifically so a write-then-read-back round trip
stays byte-for-bit equal — silently injecting defaults would make the round-trip test
in `scripts/dev_phase2_run.py` (and any future caller relying on exact equality) lie
about whether the data survived unchanged.

## Phase 3 — Literature tools: Sciverse, MinerU, OpenAlex (2026-07-05)

Implemented `src/tools/{http_client,sciverse_tools,mineru_tools,web_fallback_tools}.py`
against the real APIs (no mocks) via `scripts/dev_phase3_run.py`. All 7 checks passed
on the first real run, including a genuine end-to-end MinerU parse of the STORM paper
(arXiv:2402.14207 — the same paper `survey-outline-design` is grounded in).

### 1. All 15 sampled real hits had full text — the 404 path had to be forced to get a real test of it

`资料.md` describes 404 `CONTENT_NOT_FOUND` as common, but in this one sample of 15
hits for "retrieval augmented generation for scientific literature", zero were missing
full text. `read_paper_fulltext`'s 404 handling was still verified for real — by
calling it with a well-formed-but-nonexistent 64-char all-zero `doc_id` — but this
means the *organic* hit rate for missing full text has NOT actually been observed yet
at any real frequency. Do not assume 404s are rare based on this one run; Phase 6
(Researcher, dozens of real Tier B papers) is where the true frequency will show up.

### 2. `get_resource`'s original `-> bytes` signature couldn't satisfy the ToolRegistry contract

`safe_tool_result()` (src/core/tool_registry.py) calls `json.dumps(result)` on whatever
a tool handler returns — raw `bytes` isn't JSON-serializable, and returning it directly
would break the very first time this tool got registered into a real `ToolRegistry`.
Changed the signature to `get_resource(file_name, output_path) -> dict`, mirroring
`generate_research_figure`'s existing pattern (write to disk, return a small
descriptive dict) rather than trying to thread raw bytes through the same envelope
every other tool uses.

### 3. Signed download URLs (MinerU's `file_urls[0]` PUT target, `full_zip_url`) are NOT run through `net_guard`'s static allowlist

`config/tool_permissions.yaml`'s `network_allowlist` is exact-hostname, no wildcards —
appropriate for first-party API hosts we call directly, but MinerU hands back
short-lived signed URLs on what is likely a separate object-storage domain for the
actual upload PUT and the result zip GET. Requiring those exact hosts to be
pre-enumerated in a static config isn't practical (the host could change, or be
account-specific). `mineru_tools.py` deliberately calls `httpx` directly for exactly
those two requests (the PUT to `file_urls[0]`, the GET of `full_zip_url`), bypassing
`guarded_request()`, with an inline comment explaining why: the URL was handed back by
an already-allowlisted, authenticated MinerU call, not an arbitrary new host reached on
the model's say-so. Every other request in this codebase still goes through
`guarded_request()` — this is a narrow, documented exception, not a precedent for
skipping the guard elsewhere. Phase 12 (sandbox hardening) should re-examine this
specific carve-out rather than assume it's already been hardened.

### 4. MinerU's poll `state` includes `"pending"`, not just `running`/`done`/`failed`

代码构建计划.md and 资料.md only mention `running`/`done`/`failed`. The real poll loop
in `scripts/dev_phase3_run.py` observed `pending` first (before `running`). This didn't
require a code change — `check_pdf_task`'s generic "not done, not failed" branch
already handles any unrecognized state by reporting it back rather than assuming only
those three exact values — but it's worth recording so nobody "fixes" that branch into
a strict enum check later.

### 5. `search_literature(mode="structured")` now actually forwards `query` alongside `filters`

Caught during implementation, before any real test ran: the first draft of the
structured branch silently dropped the `query` argument entirely (only `filters` and
`page`/`page_size` were forwarded). Fixed to include `query` in the payload when
non-empty. This still never emits a `sort` field (there is no `sort` parameter on this
function yet), which is what actually avoids 资料.md's documented `query`+`sort`
conflict — not filtering `query` out.

## Phase 4 — Planner: first real business decisions (2026-07-05)

Implemented `src/agents/planner.py` (+ two new reusable pieces: `src/providers/factory.py`
and `src/tools/registry_factory.py`) and ran it for real against the project's actual
topic, **"World Models"** (not the generic §3.5 demo topic — see below). Two real bugs
surfaced and got fixed before the first clean end-to-end pass; one substantive content
finding came out of the required human MECE read.

### 1. Intern-S2-Preview's hosted API rejects more than one `system`-role message

`context_builder.py:build_messages()` originally emitted constitution + role prompt +
each skill body as **separate** `system`-role messages (one prefix boundary per part,
per the original §2.4/§2.5 prompt-cache reasoning). The very first real multi-part
Planner call (constitution + `planner_intake_system.md`, 2 system messages) came back
with `finish_reason: "error"` and `content: "in prompt processing error"` — confirmed
via a minimal repro that a single merged system message succeeds immediately with the
exact same content. **Fixed**: `build_messages()` now concatenates all prefix parts
(constitution, role prompt, skill bodies) into one `system`-role message, joined with
`\n\n---\n\n`. The ordering and "fixed prefix, never edited" property are preserved —
only the physical message count changed. This is not documented anywhere in 资料.md;
it's a hosted-API behavior discovered by hitting it directly. Any future prompt-cache
tuning work should re-test this assumption if the hosting setup ever changes.

Red herring ruled out along the way: I initially suspected the Chinese text in
`planner_intake_system.md` (references like "设计框架.md §3.5") had been corrupted to
mojibake, because printing it to this Windows terminal showed replacement characters.
Verified with `ord()` on the actual decoded codepoints that the in-memory string and
on-disk UTF-8 bytes were both completely correct — the garbled display was purely a
terminal/console codepage limitation in how the diagnostic output was captured, not a
real data problem. Worth remembering: don't trust "does this look right when printed to
this Windows terminal" as a correctness check for non-ASCII content — check codepoints
or byte-level content directly instead.

### 2. Even with the constitution's "JSON only, no prose, no fences" instruction, real output needed a robust extractor + corrective retry

`generate_outline`'s first real call (after fix #1) came back `finish_reason: "stop"`
with several paragraphs of reasoning prose, a ` ```json ` fence, and then JSON that was
cut off mid-string before the closing brace — i.e. the model narrated its perspective
synthesis in prose *before* emitting the JSON, wrapped it anyway, and stopped before
finishing it. This is exactly the tool-output-instability risk 资料.md §2.4 flags for
this Preview model, just showing up in plain-text output instead of `tool_calls`.
**Fixed** by adding `src/core/json_output.py`: `extract_json_object()` tries the whole
trimmed response, then a fenced block, then the substring between the first `{` and
last `}`; `run_stage_expecting_json()` wraps `run_stage` with a corrective-retry loop
(up to `max_correction_rounds`, default 2) that appends an explicit "re-emit ONLY the
complete JSON object" message and retries on the same growing conversation — the exact
same shape as `agent_loop.py`'s existing tool-call corrective-retry, applied one layer
up. Every future JSON-expecting stage (Corpus Builder, Verifier, etc.) should call
`run_stage_expecting_json` rather than hand-rolling its own `json.loads`.

### 3. `normalize_task_intake`/`generate_outline` needed a provider factory and a tool-registry factory that didn't exist yet

The original stub signatures (`normalize_task_intake(raw_topic, overrides=None)`,
`generate_outline(intake)`) don't take a `ModelProvider` parameter, implying each agent
should obtain its provider from somewhere shared rather than constructing
`InternS2Provider()` directly (which would hard-code away the whole point of §11's
provider-swap design). Added `src/providers/factory.py:get_default_provider()` (reads
`MODEL_PROVIDER` from `.env`) and `src/tools/registry_factory.py:build_tool_registry()`
(builds a `ToolRegistry` from a list of tool names, pulling timeout/retries from
`config/tool_permissions.yaml`) — both intentionally scoped to only what's implemented
so far (`search_literature`, `get_citation_network`) and meant to grow one builder per
tool as each subsequent phase implements its agent.

### 4. Real "World Models" outline: one substantive MECE finding from the required human read

Ran the pipeline against the project's actual survey topic, "World Models" (per
project-owner direction — this replaces the generic §3.5 demo topic as the real test
case for every phase from here on; `DEFAULT_DEMO_TOPIC` stays in code only as the
documented empty-input fallback). The resulting 8-section outline
(`runs/dev-phase4/outline.json`) passes Collectively Exhaustive cleanly (all 7
discovered perspectives map to at least one section, no silent gaps) but has one
**Mutually Exclusive** risk per `mece-and-perspective-checklist.md`: "Latent Variable
Architectures for Environment Encoding" (sec-2) and "Temporal Modeling: Recurrent and
Transformer Networks" (sec-3) would likely draw on largely the same core citations
(Ha & Schmidhuber 2018, PlaNet, Dreamer/DreamerV2/DreamerV3 are simultaneously "latent
variable architectures" and "recurrent temporal models") — this is structurally the
same overlap pattern as the checklist's own worked example (retrieval-strategy vs.
system-architecture papers). Not fixed in this phase: Phase 4's scope is proving the
mechanism and exercising the human-MECE-read gate, not hand-tuning one outline's
content, and 80% MECE is explicitly an acceptable bar per the checklist's own
calibration guidance. Flagged here so Phase 10 (or an explicit outline-revision pass
via `planner_outline_revision_task`) re-checks whether this merge is worth making once
Corpus Builder's actual per-section paper assignment (Phase 5) shows how much real
citation overlap there is between these two sections.

## Open items carried into later phases

- The tool-calling reliability risk (資料.md §2.4 point 2) was not stress-tested here
  (one clean trial). Phase 6's multi-tool-call Researcher loop is the first place this
  will get real exercise across many turns — watch for it there, don't assume Phase 0
  cleared it for good.
- `internlm.intern-ai.org.cn` remains unexercised. If a future Intern key (e.g. a
  swapped organizer-provided key per 赛题.md's requirement) fails against
  `chat.intern-ai.org.cn`, the alternate-host retry in `intern_s2.py` should catch it
  automatically — but re-confirm by rereading `runs/dev-phase0/intern_s2_raw_response.json`'s
  `host_used` field after any key swap.
