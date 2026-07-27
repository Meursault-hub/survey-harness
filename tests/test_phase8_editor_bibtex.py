from __future__ import annotations

from src.agents.editor import markdown_to_latex
from src.tools.bibtex_tools import generate_bibtex


def test_markdown_to_latex_preserves_citations_and_escapes_text() -> None:
    latex = markdown_to_latex(r"RSSM models use latent states & planning \cite{dreamer-2019}.")
    assert r"\cite{dreamer-2019}" in latex
    assert r"\&" in latex
    assert "dreamer-2019" in latex


def test_generate_bibtex_uses_existing_bibkey_and_cleans_author_bytes() -> None:
    entry = generate_bibtex(
        {
            "bibkey": "world-models-2026-abc123",
            "title": "World Models & Planning",
            "authors": ["[[115 104 101 114 114 121 32 121 97 110 103]]"],
            "year": 2026,
            "doi": "10.1234/demo_1",
        }
    )
    assert "@article{world-models-2026-abc123," in entry
    assert r"World Models \& Planning" in entry
    assert "Sherry Yang" in entry
    assert r"10.1234/demo\_1" in entry
