"""Stage 2a: Corpus Builder — deterministic dedup/scoring + Tier A batch scoring
orchestration. See 设计框架.md §18.1/§18.2. This is the module that makes the ~100-150
reference scale tractable: it never issues one model call per candidate paper.
"""
from __future__ import annotations

import asyncio
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz

from src.core.agent_loop import StageContext
from src.core.context_builder import build_messages, load_skill_body
from src.core.json_output import run_stage_expecting_json_array
from src.prompts.templates import corpus_builder_scoring_batch_task
from src.providers.base import ModelProvider
from src.providers.factory import get_default_provider
from src.tools.registry_factory import build_tool_registry
from src.tools.sciverse_tools import search_literature

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "src" / "prompts"
SKILLS_DIR = REPO_ROOT / "skills"
CURRENT_YEAR = 2026
TITLE_DUPLICATE_THRESHOLD = 94
DEFAULT_SCORING_CONFIG = {
    "tier_b_promotion_min_score": 8,
    "final_score_weights": {
        "ai_relevance": 0.5,
        "recency": 0.2,
        "citation": 0.15,
        "fulltext_available": 0.15,
    },
}


def _clean_text(value: Any, max_chars: int | None = None) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars].rstrip() if max_chars is not None else text


def _normalize_title(title: str) -> str:
    title = _clean_text(title).lower()
    title = re.sub(r"[^a-z0-9]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()


def _as_int(value: Any, default: int = 0) -> int:
    if value in (None, "", -1):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _merge_section_ids(*values: Any) -> list[str]:
    merged: list[str] = []
    for value in values:
        if not value:
            continue
        items = value if isinstance(value, list) else [value]
        for item in items:
            if item and item not in merged:
                merged.append(str(item))
    return merged


def _candidate_quality(candidate: dict[str, Any]) -> tuple[int, int, int, int]:
    return (
        1 if candidate.get("doi") else 0,
        len(_clean_text(candidate.get("abstract"))),
        _as_int(candidate.get("citation_count")) + 2 * _as_int(candidate.get("influential_citation_count")),
        _as_int(candidate.get("year")),
    )


def _merge_duplicate(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    keep, other = (incoming, existing) if _candidate_quality(incoming) > _candidate_quality(existing) else (existing, incoming)
    merged = dict(keep)
    merged["source_section_ids"] = _merge_section_ids(keep.get("source_section_ids"), other.get("source_section_ids"))
    if not merged.get("doi"):
        merged["doi"] = other.get("doi")
    for field in ("citation_count", "influential_citation_count"):
        merged[field] = max(_as_int(keep.get(field), -1), _as_int(other.get(field), -1))
    return merged


def _normalize_candidate(raw: dict[str, Any]) -> dict[str, Any]:
    doc_id = _clean_text(raw.get("doc_id") or raw.get("document_id") or raw.get("id") or raw.get("unique_id"))
    title = _clean_text(raw.get("title") or raw.get("display_name"))
    abstract = _clean_text(raw.get("abstract") or raw.get("summary") or raw.get("snippet") or raw.get("text"))
    year = _as_int(raw.get("year") or raw.get("publication_published_year") or raw.get("published_year"))
    return {
        "doc_id": doc_id or f"title:{_normalize_title(title)}",
        "unique_id": _clean_text(raw.get("unique_id")),
        "doi": _clean_text(raw.get("doi")).lower() or None,
        "title": title,
        "abstract": abstract,
        "authors": raw.get("authors") or [],
        "year": year,
        "citation_count": _as_int(raw.get("citation_count"), -1),
        "influential_citation_count": _as_int(raw.get("influential_citation_count"), -1),
        "primary_topic": raw.get("primary_topic"),
        "source_section_ids": _merge_section_ids(raw.get("source_section_ids")),
        "source_query": raw.get("source_query"),
    }


def _extract_candidate_records(search_result: dict[str, Any], section_id: str, query: str) -> list[dict[str, Any]]:
    raw_items = search_result.get("results") or search_result.get("hits") or []
    candidates: list[dict[str, Any]] = []
    for item in raw_items:
        record = item.get("paper") if isinstance(item, dict) else None
        if not isinstance(record, dict):
            record = item if isinstance(item, dict) else {}
        flattened = dict(record)
        for key in ("doc_id", "doi", "title", "abstract", "authors", "year", "citation_count", "influential_citation_count", "primary_topic", "unique_id"):
            if key not in flattened and isinstance(item, dict) and key in item:
                flattened[key] = item[key]
        flattened["source_section_ids"] = [section_id]
        flattened["source_query"] = query
        normalized = _normalize_candidate(flattened)
        if normalized["title"] and normalized["abstract"]:
            candidates.append(normalized)
    return candidates


def dedupe_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """DOI exact match, then fuzzy title match (rapidfuzz). Runs on the raw 150-300
    candidate pool from search_literature before any model call."""
    kept: list[dict[str, Any]] = []
    doi_to_index: dict[str, int] = {}
    title_keys: list[str] = []

    for raw in candidates:
        candidate = _normalize_candidate(raw)
        if not candidate["title"]:
            continue
        doi = candidate.get("doi")
        if doi and doi in doi_to_index:
            idx = doi_to_index[doi]
            kept[idx] = _merge_duplicate(kept[idx], candidate)
            title_keys[idx] = _normalize_title(kept[idx]["title"])
            continue

        title_key = _normalize_title(candidate["title"])
        duplicate_idx: int | None = None
        for idx, existing_title_key in enumerate(title_keys):
            if not title_key or not existing_title_key:
                continue
            if fuzz.token_set_ratio(title_key, existing_title_key) >= TITLE_DUPLICATE_THRESHOLD:
                duplicate_idx = idx
                break
        if duplicate_idx is not None:
            kept[duplicate_idx] = _merge_duplicate(kept[duplicate_idx], candidate)
            title_keys[duplicate_idx] = _normalize_title(kept[duplicate_idx]["title"])
            if kept[duplicate_idx].get("doi"):
                doi_to_index[kept[duplicate_idx]["doi"]] = duplicate_idx
            continue

        if doi:
            doi_to_index[doi] = len(kept)
        kept.append(candidate)
        title_keys.append(title_key)

    return kept


async def collect_candidates_from_outline(outline: dict[str, Any], top_k_per_query: int = 12) -> list[dict[str, Any]]:
    """Runs real Sciverse search for every Phase 4 outline key question. This is used
    only when runs/dev-phase5/candidates_raw.json is absent or explicitly regenerated;
    the scorer can otherwise reuse that raw artifact to avoid burning API time."""
    candidates: list[dict[str, Any]] = []
    topic = outline.get("topic", "World Models")
    for section in outline.get("sections", []):
        section_id = section["id"]
        for question in section.get("key_questions", []):
            query = f"{topic}: {question}"
            result = await search_literature(query=query, mode="semantic", top_k=top_k_per_query)
            if result.get("ok") is False:
                continue
            candidates.extend(_extract_candidate_records(result, section_id=section_id, query=query))
    return candidates


def _candidate_for_model(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "doc_id": candidate["doc_id"],
        "title": _clean_text(candidate.get("title"), 240),
        "abstract": _clean_text(candidate.get("abstract") or "No abstract available.", 1600),
    }


def _is_rate_limit_error(error: Exception) -> bool:
    text = repr(error)
    return "-20048" in text or "请求过于频繁" in text or "rate" in text.lower()


def _validate_scored_entry(entry: Any, fallback_candidate: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(entry, dict):
        entry = {}
    extraction = entry.get("extraction") if isinstance(entry.get("extraction"), dict) else {}
    key_findings = extraction.get("key_findings") or []
    if isinstance(key_findings, str):
        key_findings = [key_findings]
    score = min(10.0, max(1.0, round(_as_float(entry.get("score"), 1.0), 1)))
    subtopic = entry.get("subtopic")
    if score < 5:
        subtopic = None
    return {
        "doc_id": _clean_text(entry.get("doc_id")) or fallback_candidate["doc_id"],
        "score": score,
        "subtopic": _clean_text(subtopic) if subtopic else None,
        "extraction": {
            "design": _clean_text(extraction.get("design") or "Abstract-level design not extracted."),
            "key_findings": [_clean_text(x) for x in key_findings[:3] if _clean_text(x)] or ["Abstract-level finding not extracted."],
            "limitations": _clean_text(extraction.get("limitations") or "No explicit limitations extracted from the abstract."),
        },
    }


async def score_candidates_in_batches(
    candidates: list[dict[str, Any]],
    batch_size: int = 40,
    *,
    topic: str = "World Models",
    must_cover: list[str] | None = None,
    target_subtopics: tuple[int, int] = (5, 10),
    provider: ModelProvider | None = None,
    batch_log_dir: Path | None = None,
    resume: bool = True,
    batch_sleep_seconds: float = 0,
    rate_limit_sleep_seconds: float = 15,
    rate_limit_retries: int = 3,
) -> list[dict[str, Any]]:
    """Tier A (§18.1): for each batch of `batch_size` title+abstract pairs, ONE model
    call returns a JSON array of {doc_id, score(1-10), subtopic, extraction:
    {design, key_findings, limitations}}. Uses the corpus-scoring-and-selection skill's
    rubric (skills/corpus-scoring-and-selection/SKILL.md)."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    provider = provider or get_default_provider()
    system_prompt = (PROMPTS_DIR / "corpus_builder_scoring_system.md").read_text(encoding="utf-8")
    skill_body = load_skill_body(SKILLS_DIR / "corpus-scoring-and-selection")
    scored: list[dict[str, Any]] = []
    if batch_log_dir is not None:
        batch_log_dir.mkdir(parents=True, exist_ok=True)
    progress_path = batch_log_dir / "progress.jsonl" if batch_log_dir is not None else None

    for start in range(0, len(candidates), batch_size):
        batch_no = start // batch_size + 1
        batch = [_normalize_candidate(c) for c in candidates[start : start + batch_size]]
        batch_path = batch_log_dir / f"batch_{batch_no:04d}.jsonl" if batch_log_dir is not None else None
        if resume and batch_path is not None and batch_path.exists():
            loaded: list[dict[str, Any]] = []
            with open(batch_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        loaded.append(json.loads(line))
            scored.extend(loaded)
            print(
                f"[Phase 5] resume batch {batch_no} -> ok, "
                f"{len(loaded)} papers loaded, cumulative={len(scored)}"
            )
            continue

        task_message = corpus_builder_scoring_batch_task(
            topic=topic,
            must_cover=must_cover or [],
            target_subtopics=target_subtopics,
            batch=[_candidate_for_model(c) for c in batch],
        )
        messages = build_messages(system_prompt, [skill_body], [], task_message)
        ctx = StageContext(messages=messages, tool_names=[], max_turns=4)
        try:
            raw_entries = None
            for rate_attempt in range(rate_limit_retries + 1):
                try:
                    raw_entries = await run_stage_expecting_json_array(
                        ctx,
                        provider,
                        build_tool_registry([]),
                        label=f"corpus_builder_batch_{batch_no}",
                        max_correction_rounds=2,
                    )
                    break
                except Exception as e:
                    if not _is_rate_limit_error(e) or rate_attempt >= rate_limit_retries:
                        raise
                    if progress_path is not None:
                        with open(progress_path, "a", encoding="utf-8") as f:
                            f.write(
                                json.dumps(
                                    {
                                        "batch_index": batch_no,
                                        "start": start,
                                        "count": len(batch),
                                        "status": "rate_limited_sleep",
                                        "attempt": rate_attempt + 1,
                                        "sleep_seconds": rate_limit_sleep_seconds,
                                        "error": repr(e),
                                    },
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                    print(
                        f"[Phase 5] batch {batch_no} rate limited; "
                        f"sleeping {rate_limit_sleep_seconds}s before retry {rate_attempt + 1}/{rate_limit_retries}"
                    )
                    await asyncio.sleep(rate_limit_sleep_seconds)
            if raw_entries is None:
                raise RuntimeError(f"batch {batch_no} produced no model output")
        except Exception as e:
            if batch_log_dir is not None:
                error_path = batch_log_dir / f"batch_{batch_no:04d}_error.json"
                error_path.write_text(
                    json.dumps(
                        {
                            "batch_index": batch_no,
                            "start": start,
                            "count": len(batch),
                            "status": "error",
                            "error": repr(e),
                            "candidate_doc_ids": [c["doc_id"] for c in batch],
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            if len(batch) <= 1:
                raise
            mid = len(batch) // 2
            print(
                f"[Phase 5] batch {batch_no} JSON failed; splitting into "
                f"{mid}+{len(batch) - mid} for recovery"
            )
            recovered_rows: list[dict[str, Any]] = []
            for split_no, split_batch in enumerate((batch[:mid], batch[mid:]), start=1):
                split_rows = await score_candidates_in_batches(
                    split_batch,
                    batch_size=max(1, len(split_batch) // 2),
                    topic=topic,
                    must_cover=must_cover,
                    target_subtopics=target_subtopics,
                    provider=provider,
                    batch_log_dir=None,
                    resume=False,
                    batch_sleep_seconds=batch_sleep_seconds,
                    rate_limit_sleep_seconds=rate_limit_sleep_seconds,
                    rate_limit_retries=rate_limit_retries,
                )
                for row in split_rows:
                    row["batch_index"] = batch_no
                    row["batch_start"] = start
                    row["batch_split"] = split_no
                recovered_rows.extend(split_rows)
            if batch_path is not None:
                write_jsonl(batch_path, recovered_rows)
                error_path = batch_log_dir / f"batch_{batch_no:04d}_error.json" if batch_log_dir is not None else None
                if error_path is not None and error_path.exists():
                    error_path.unlink()
            if progress_path is not None:
                with open(progress_path, "a", encoding="utf-8") as f:
                    f.write(
                        json.dumps(
                            {
                                "batch_index": batch_no,
                                "start": start,
                                "count": len(recovered_rows),
                                "cumulative_after_batch": len(scored) + len(recovered_rows),
                                "status": "ok_after_split",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            scored.extend(recovered_rows)
            print(
                f"[Phase 5] recovered batch {batch_no} -> ok_after_split, "
                f"{len(recovered_rows)} papers, cumulative={len(scored)}"
            )
            if batch_sleep_seconds > 0:
                print(f"[Phase 5] sleeping {batch_sleep_seconds}s before next batch")
                await asyncio.sleep(batch_sleep_seconds)
            continue
        batch_rows: list[dict[str, Any]] = []
        by_doc_id = {
            _clean_text(entry.get("doc_id")): entry
            for entry in raw_entries
            if isinstance(entry, dict) and _clean_text(entry.get("doc_id"))
        }
        for idx, candidate in enumerate(batch):
            raw_entry = by_doc_id.get(candidate["doc_id"])
            if raw_entry is None and idx < len(raw_entries):
                raw_entry = raw_entries[idx]
            entry = _validate_scored_entry(raw_entry, candidate)
            merged = {**candidate, **entry, "ai_relevance_score": entry["score"], "evidence_level": "abstract_only"}
            merged["final_score"] = compute_final_score(merged)
            merged["batch_index"] = batch_no
            merged["batch_start"] = start
            batch_rows.append(merged)
        if batch_path is not None:
            write_jsonl(batch_path, batch_rows)
            error_path = batch_log_dir / f"batch_{batch_no:04d}_error.json" if batch_log_dir is not None else None
            if error_path is not None and error_path.exists():
                error_path.unlink()
        if progress_path is not None:
            with open(progress_path, "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "batch_index": batch_no,
                            "start": start,
                            "count": len(batch_rows),
                            "cumulative_after_batch": len(scored) + len(batch_rows),
                            "status": "ok",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        scored.extend(batch_rows)
        print(
            f"[Phase 5] scored batch {batch_no} -> ok, "
            f"{len(batch)} papers, cumulative={len(scored)}"
        )
        if batch_sleep_seconds > 0 and start + batch_size < len(candidates):
            print(f"[Phase 5] sleeping {batch_sleep_seconds}s before next batch")
            await asyncio.sleep(batch_sleep_seconds)
    return scored


def compute_final_score(candidate: dict[str, Any]) -> float:
    """§18.2 weighted formula: 0.5*ai_relevance + 0.2*recency + 0.15*citation_score +
    0.15*fulltext_available. Weights come from config/scale_tiers.yaml:scoring."""
    weights = candidate.get("scoring_weights") or DEFAULT_SCORING_CONFIG["final_score_weights"]
    ai_score = _as_float(candidate.get("ai_relevance_score", candidate.get("score")), 1.0)
    ai_norm = min(1.0, max(0.0, (ai_score - 1.0) / 9.0))

    year = _as_int(candidate.get("year"))
    recency_score = 0.0 if not year else min(1.0, max(0.0, 1.0 - ((CURRENT_YEAR - year) / 20.0)))

    citation_signal = max(0, _as_int(candidate.get("citation_count"))) + 2 * max(
        0, _as_int(candidate.get("influential_citation_count"))
    )
    citation_score = min(1.0, math.log1p(citation_signal) / math.log1p(1000))

    if "fulltext_available" in candidate:
        fulltext_score = 1.0 if bool(candidate["fulltext_available"]) else 0.0
    else:
        fulltext_score = 0.5 if len(_clean_text(candidate.get("doc_id"))) == 64 else 0.0

    final = (
        weights["ai_relevance"] * ai_norm
        + weights["recency"] * recency_score
        + weights["citation"] * citation_score
        + weights["fulltext_available"] * fulltext_score
    )
    return round(final, 4)


def _slug_words(text: str, max_words: int = 4) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in {"a", "an", "the", "of", "for", "and", "to"}]
    return "-".join(words[:max_words]) or "paper"


def make_bibkey(candidate: dict[str, Any]) -> str:
    year = _as_int(candidate.get("year")) or "nd"
    doc_suffix = _clean_text(candidate.get("doc_id"))[:6] or "manual"
    return f"{_slug_words(candidate.get('title', 'paper'))}-{year}-{doc_suffix}"


def _rank_with_subtopic_diversity(candidates: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    ranked = sorted(candidates, key=lambda c: (c.get("final_score", 0), c.get("score", 0)), reverse=True)
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    subtopics = [s for s in sorted({c.get("subtopic") for c in ranked if c.get("subtopic")})]
    for subtopic in subtopics:
        for candidate in ranked:
            if candidate["doc_id"] not in selected_ids and candidate.get("subtopic") == subtopic:
                selected.append(candidate)
                selected_ids.add(candidate["doc_id"])
                break
        if len(selected) >= limit:
            return selected
    for candidate in ranked:
        if candidate["doc_id"] not in selected_ids:
            selected.append(candidate)
            selected_ids.add(candidate["doc_id"])
        if len(selected) >= limit:
            break
    return selected


def select_corpus(
    scored_candidates: list[dict[str, Any]], outline: dict[str, Any], tier_config: dict[str, Any]
) -> dict[str, Any]:
    """Per-section quota cutoff (refs_per_section) + subtopic diversity, then flags the
    top `tier_b_deep_dive_papers` count (score >= tier_b_promotion_min_score) for full-
    text deep dive in src/agents/researcher.py."""
    refs_min, refs_max = tier_config.get("refs_per_section", [8, 15])
    target_min, target_max = tier_config.get("target_references", [80, 150])
    tier_b_min, tier_b_max = tier_config.get("tier_b_deep_dive_papers", [15, 25])
    scoring_config = tier_config.get("scoring", DEFAULT_SCORING_CONFIG)
    tier_b_threshold = scoring_config.get("tier_b_promotion_min_score", DEFAULT_SCORING_CONFIG["tier_b_promotion_min_score"])

    normalized = []
    for candidate in scored_candidates:
        item = _normalize_candidate(candidate)
        item.update(candidate)
        item["final_score"] = candidate.get("final_score", compute_final_score(item))
        item["bibkey"] = candidate.get("bibkey") or make_bibkey(item)
        item.setdefault("selected_section_ids", [])
        normalized.append(item)

    by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for candidate in normalized:
        for section_id in candidate.get("source_section_ids") or []:
            by_section[section_id].append(candidate)

    selected_by_id: dict[str, dict[str, Any]] = {}
    section_assignments: dict[str, list[str]] = {}
    for section in outline.get("sections", []):
        section_id = section["id"]
        section_pool = by_section.get(section_id) or normalized
        picked = _rank_with_subtopic_diversity(section_pool, refs_max)
        section_assignments[section_id] = []
        for paper in picked:
            doc_id = paper["doc_id"]
            selected = selected_by_id.setdefault(doc_id, dict(paper))
            selected["selected_section_ids"] = _merge_section_ids(selected.get("selected_section_ids"), [section_id])
            section_assignments[section_id].append(doc_id)

    if len(selected_by_id) < target_min:
        remaining = [c for c in sorted(normalized, key=lambda c: c.get("final_score", 0), reverse=True) if c["doc_id"] not in selected_by_id]
        for paper in remaining:
            selected_by_id[paper["doc_id"]] = dict(paper, selected_section_ids=paper.get("source_section_ids") or [])
            if len(selected_by_id) >= min(target_min, len(normalized)):
                break

    selected = sorted(selected_by_id.values(), key=lambda c: c.get("final_score", 0), reverse=True)[:target_max]
    selected_ids = {paper["doc_id"] for paper in selected}
    for section_id, doc_ids in list(section_assignments.items()):
        section_assignments[section_id] = [doc_id for doc_id in doc_ids if doc_id in selected_ids]

    tier_b_candidates = [
        paper for paper in selected
        if _as_float(paper.get("score"), 0) >= tier_b_threshold
    ]
    if len(tier_b_candidates) < tier_b_min:
        tier_b_candidates = selected[: min(tier_b_min, len(selected))]
    tier_b = tier_b_candidates[: min(tier_b_max, len(tier_b_candidates))]
    tier_b_ids = {paper["doc_id"] for paper in tier_b}
    for paper in selected:
        paper["tier_b_promoted"] = paper["doc_id"] in tier_b_ids
        paper["evidence_level"] = "fulltext_pending" if paper["tier_b_promoted"] else "abstract_only"

    distribution = score_distribution(selected)
    distribution["selected_count"] = len(selected)
    distribution["tier_b_count"] = len(tier_b)
    distribution["section_assignment_counts"] = {k: len(v) for k, v in section_assignments.items()}

    return {
        "selected_papers": selected,
        "tier_b_promotion_list": [
            {
                "doc_id": paper["doc_id"],
                "bibkey": paper["bibkey"],
                "title": paper["title"],
                "score": paper.get("score"),
                "final_score": paper.get("final_score"),
                "selected_section_ids": paper.get("selected_section_ids", []),
            }
            for paper in tier_b
        ],
        "section_assignments": section_assignments,
        "distribution": distribution,
    }


def score_distribution(scored_candidates: list[dict[str, Any]]) -> dict[str, Any]:
    buckets = {"high_8_10": 0, "medium_5_7": 0, "low_1_4": 0}
    for candidate in scored_candidates:
        score = _as_float(candidate.get("score"), 0)
        if score >= 8:
            buckets["high_8_10"] += 1
        elif score >= 5:
            buckets["medium_5_7"] += 1
        else:
            buckets["low_1_4"] += 1
    total = len(scored_candidates) or 1
    return {
        "total": len(scored_candidates),
        "buckets": buckets,
        "ratios": {name: round(count / total, 4) for name, count in buckets.items()},
        "subtopics": dict(Counter(c.get("subtopic") or "<none>" for c in scored_candidates)),
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
