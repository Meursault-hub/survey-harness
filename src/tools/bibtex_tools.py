"""Deterministic (non-LLM) BibTeX generation from Sciverse/OpenAlex metadata. See
设计框架.md §10 — LLMs generating citation entries directly is a documented hallucination
hot-spot (§14.1, "BibTeX Citation Hallucinations in Scientific Publishing Agents"), so
this path is pure code, never a model call.
"""
from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz


def _clean_text(value: Any) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _decode_byte_author(value: str) -> str | None:
    numbers = [int(n) for n in re.findall(r"\b\d{2,3}\b", value)]
    if not numbers or any(n < 32 or n > 126 for n in numbers):
        return None
    decoded = bytes(numbers).decode("ascii", errors="ignore")
    decoded = re.sub(r"\s+", " ", decoded).strip(" ,;[]")
    return decoded.title() if decoded and len(decoded) <= 80 else None


def _clean_author(author: Any) -> str | None:
    if isinstance(author, dict):
        author = author.get("name") or author.get("display_name") or author.get("author")
    text = _clean_text(author)
    if not text:
        return None
    if re.search(r"\[\[\d{2,3}", text):
        text = _decode_byte_author(text) or ""
    text = re.sub(r"[^A-Za-z .,'-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    if not text or len(text) < 2 or len(text) > 80:
        return None
    return text.title()


def _authors_for_bibtex(authors: Any) -> str:
    if not isinstance(authors, list):
        authors = [authors] if authors else []
    cleaned: list[str] = []
    for raw in authors:
        author = _clean_author(raw)
        if author and author not in cleaned:
            cleaned.append(author)
        if len(cleaned) >= 8:
            break
    return " and ".join(cleaned) if cleaned else "{Unknown}"


def _escape_bibtex(value: Any) -> str:
    text = _clean_text(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def _normalize_title(title: str) -> str:
    title = _clean_text(title).lower()
    title = re.sub(r"[^a-z0-9]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()


def _entry_key(paper_metadata: dict[str, Any]) -> str:
    bibkey = _clean_text(paper_metadata.get("bibkey"))
    if bibkey:
        return bibkey
    title = _normalize_title(paper_metadata.get("title", "paper"))
    words = [w for w in title.split() if w not in {"a", "an", "the", "of", "for", "and", "to"}]
    year = _clean_text(paper_metadata.get("year")) or "nd"
    suffix = _clean_text(paper_metadata.get("doc_id"))[:6] or "manual"
    return "-".join([*(words[:4] or ["paper"]), year, suffix])


def generate_bibtex(paper_metadata: dict[str, Any]) -> str:
    """title/author/year/venue/doi -> one BibTeX entry. Bibkey derived deterministically
    (firstauthor+year+shorttitle), collision-suffixed."""
    key = _entry_key(paper_metadata)
    title = _escape_bibtex(paper_metadata.get("title") or "Untitled")
    authors = _authors_for_bibtex(paper_metadata.get("authors"))
    year = _clean_text(paper_metadata.get("year")) or "n.d."
    venue = _escape_bibtex(
        paper_metadata.get("venue")
        or paper_metadata.get("journal")
        or paper_metadata.get("publication_venue")
        or paper_metadata.get("primary_topic")
        or "Preprint"
    )
    doi = _clean_text(paper_metadata.get("doi"))
    url = _clean_text(paper_metadata.get("url"))

    lines = [
        f"@article{{{key},",
        f"  title = {{{title}}},",
        f"  author = {{{authors}}},",
        f"  year = {{{_escape_bibtex(year)}}},",
        f"  journal = {{{venue}}},",
    ]
    if doi:
        lines.append(f"  doi = {{{_escape_bibtex(doi)}}},")
    if url:
        lines.append(f"  url = {{{_escape_bibtex(url)}}},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def dedupe_by_doi_or_title(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """DOI exact match first, then rapidfuzz title similarity fallback (资料.md-style
    dedup, see 设计框架.md §18.2)."""
    kept: list[dict[str, Any]] = []
    doi_to_index: dict[str, int] = {}
    title_keys: list[str] = []
    for entry in entries:
        doi = _clean_text(entry.get("doi")).lower()
        if doi and doi in doi_to_index:
            idx = doi_to_index[doi]
            kept[idx] = {**kept[idx], **{k: v for k, v in entry.items() if v not in (None, "", [])}}
            continue
        title_key = _normalize_title(entry.get("title", ""))
        duplicate_idx = None
        for idx, existing in enumerate(title_keys):
            if title_key and existing and fuzz.token_set_ratio(title_key, existing) >= 94:
                duplicate_idx = idx
                break
        if duplicate_idx is not None:
            kept[duplicate_idx] = {**kept[duplicate_idx], **{k: v for k, v in entry.items() if v not in (None, "", [])}}
            continue
        if doi:
            doi_to_index[doi] = len(kept)
        kept.append(dict(entry))
        title_keys.append(title_key)
    return kept


def generate_bibtex_file(entries: list[dict[str, Any]]) -> str:
    """Renders a stable refs.bib body from selected paper metadata."""
    seen: set[str] = set()
    rendered: list[str] = []
    for entry in dedupe_by_doi_or_title(entries):
        key = _entry_key(entry)
        if key in seen:
            continue
        seen.add(key)
        rendered.append(generate_bibtex(entry))
    return "\n".join(rendered)
