from __future__ import annotations

from src.core.json_output import extract_json_array, extract_json_object


def test_extract_json_array_from_fenced_output() -> None:
    text = """Here is the result:
```json
[{"doc_id": "a", "score": 8.0}]
```
"""
    assert extract_json_array(text, "batch") == [{"doc_id": "a", "score": 8.0}]


def test_extract_json_array_from_prose_wrapped_output() -> None:
    text = 'prefix text [{"doc_id": "a"}, {"doc_id": "b"}] trailing text'
    assert extract_json_array(text, "batch") == [{"doc_id": "a"}, {"doc_id": "b"}]


def test_extract_json_object_still_requires_object() -> None:
    assert extract_json_object('noise {"ok": true} done', "obj") == {"ok": True}
