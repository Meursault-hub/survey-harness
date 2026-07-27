# ACM acmart Cheatsheet (for the Editor stage)

Distilled from `论文模版/manuscript.tex`. Full template lives outside this repo — see
`ACM_TEMPLATE_DIR` in `config/settings.py`; do not copy `acmart.cls`/`.bst` into the run
directory, reference them via `TEXINPUTS`/`BSTINPUTS` instead (`src/tools/latex_tools.py`).

## Document class

```tex
\documentclass[manuscript,screen]{acmart}
```
`manuscript` = single-column review/preprint style (what this project uses by default);
do not modify margins, spacing, or typeface packages (`lmodern`/`ltimes` are forbidden —
acmart requires the Libertine family) — acmart's rules explicitly disallow template
modification.

## Title / authors / abstract

```tex
\title[short title]{Full Title}
\author{Name} \affiliation{\institution{...} \city{...} \country{...}}
\renewcommand{\shortauthors}{Family et al.}
\begin{abstract} ... \end{abstract}
```

## Sections

Standard `\section`/`\subsection`/`\subsubsection`, numbered — never simulate a heading
with bold/italic text on a paragraph's first words.

## Tables

```tex
\begin{table}
  \caption{Caption goes ABOVE the table}
  \label{tab:my-table}
  \begin{tabular}{ccl}
    \toprule
    Col A & Col B & Comments \\
    \midrule
    ... & ... & ... \\
    \bottomrule
  \end{tabular}
\end{table}
```
Use `table*` for a full-width table. Always use `booktabs` rules; never fixed-width
`p{}` columns sized in cm — proportion relative to `\textwidth` if a table environment
needs explicit widths.

## Figures

```tex
\begin{figure}[h]
  \centering
  \includegraphics[width=\linewidth]{figures/citation_graph}
  \caption{Caption goes BELOW the figure}
  \Description{Plain-text description, <2000 chars, for accessibility. Do not just
  repeat the caption — describe what the caption/body text does not already convey.}
\end{figure}
```
`\Description` is mandatory for every non-decorative figure.

## Equations

Inline: `$...$` or `\begin{math}...\end{math}`. Numbered display: `equation`
environment. Unnumbered display: `displaymath`.

## Citations and bibliography

```tex
\bibliographystyle{ACM-Reference-Format}
\bibliography{refs}
```
`\cite{key}` — numbered by default. Use full author first names in BibTeX entries
("Donald E. Knuth", not "D. E. Knuth").

## Acknowledgments / appendix

Acknowledgments use the dedicated `acks` environment (never a numbered/unnumbered
`\section`). Appendices start with `\appendix` and are lettered, not numbered.

## Compile order

```bash
pdflatex -interaction=nonstopmode manuscript.tex
bibtex manuscript
pdflatex -interaction=nonstopmode manuscript.tex
pdflatex -interaction=nonstopmode manuscript.tex   # cross-references need the 2nd pass
```
See `latex-fixing-playbook` for what to do when any of these steps errors out.
