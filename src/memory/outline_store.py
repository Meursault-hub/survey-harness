"""outline.json read/write. See 设计框架.md §5.2 for the schema (sections, status machine
planned|researching|drafted|verified|needs_revision)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REQUIRED_TOP_LEVEL_FIELDS = ("topic", "perspectives", "sections")
_REQUIRED_SECTION_FIELDS = (
    "id", "title", "key_questions", "perspective_tags", "assigned_paper_ids", "status",
)
_VALID_STATUSES = {"planned", "researching", "drafted", "verified", "needs_revision"}


def _validate_outline(outline: dict[str, Any]) -> None:
    missing_top = [f for f in _REQUIRED_TOP_LEVEL_FIELDS if f not in outline]
    if missing_top:
        raise ValueError(f"outline.json missing required top-level field(s): {missing_top}")
    for section in outline["sections"]:
        missing = [f for f in _REQUIRED_SECTION_FIELDS if f not in section]
        if missing:
            raise ValueError(
                f"outline.json section {section.get('id', '<unknown>')!r} missing field(s): {missing}"
            )
        if section["status"] not in _VALID_STATUSES:
            raise ValueError(
                f"outline.json section {section['id']!r} has invalid status {section['status']!r}, "
                f"must be one of {sorted(_VALID_STATUSES)}"
            )


def load_outline(run_dir: Path) -> dict[str, Any]:
    with open(run_dir / "outline.json", encoding="utf-8") as f:
        outline = json.load(f)
    _validate_outline(outline)
    return outline


def save_outline(outline: dict[str, Any], run_dir: Path) -> None:
    _validate_outline(outline)
    run_dir.mkdir(parents=True, exist_ok=True)
    with open(run_dir / "outline.json", "w", encoding="utf-8") as f:
        json.dump(outline, f, ensure_ascii=False, indent=2)


def set_section_status(run_dir: Path, section_id: str, status: str, note: str | None = None) -> None:
    if status not in _VALID_STATUSES:
        raise ValueError(f"invalid status {status!r}, must be one of {sorted(_VALID_STATUSES)}")
    outline = load_outline(run_dir)
    for section in outline["sections"]:
        if section["id"] == section_id:
            section["status"] = status
            if note:
                section.setdefault("revision_notes", []).append(note)
            break
    else:
        raise KeyError(f"section {section_id!r} not found in outline.json")
    save_outline(outline, run_dir)
