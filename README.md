# Latex2Layout-Core

**Obtain ground-truth PDF layout through the TeX compiler**

[![AAAI 2026](https://img.shields.io/badge/AAAI-2026-blue)](https://ojs.aaai.org/index.php/AAAI/article/view/40349)
[![Paper](https://img.shields.io/badge/Paper-PDF-red)](Latex2Layout.pdf)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

Official core code release for [**LaTeX2Layout: High-Fidelity, Scalable Document Layout Annotation Pipeline for Layout Detection**](https://ojs.aaai.org/index.php/AAAI/article/view/40349) (AAAI 2026).

> **Feijiang Han**, Zelong Wang, Bowen Wang, Xinxin Liu, Skyler Cheung, Delip Rao, Chris Callison-Burch, Lyle Ungar
> University of Pennsylvania

---

## Intuition

LaTeX is not merely a markup language—it is a **programmable typesetting engine**. When `pdflatex` compiles a `.tex` file into a PDF, the compiler already computes precise spatial information: baselines, box dimensions, line breaks, column placement, and float positions. This layout state exists *inside* the compilation process long before anyone opens the PDF in a viewer.

Most existing document-layout datasets take a **PDF-first** route: render the page, run a PDF parser (PDFMiner, PyMuPDF, etc.), align heuristics with LaTeX or XML sources, or post-process color-tagged PDFs. These pipelines inherit parser noise like mislocalized figures, broken reading order in multi-column papers, and fragile handling of math and tables.

**LaTeX2Layout asks a different question:** if the compiler already knows where every element sits, can we **instrument the source once** and read that knowledge back from compiler traces?

This repository implements that path — **using the TeX compiler to recover the PDF's layout**, not parsing the rendered PDF after the fact:

```
LaTeX source  →  [instrument]  →  pdflatex  →  .aux metadata  →  layout JSON
                     ↑                              ↑
              no PDF parser                   no color-tagged PDF
              no reverse alignment            no post-hoc CV on pages
```

The result is deterministic, pixel-accurate PDF bounding boxes and reading order — derived from the same compilation pass that produced the PDF.

---

## Design Philosophy

### What we do

| Principle                              | Implementation                                                                                                     |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| **Compiler as ground truth**     | Inject lightweight `zref` / `lineno` / `\fbox` hooks; metadata is emitted into `.aux` during compilation   |
| **Source-level instrumentation** | `latex_marker/` wraps titles, headings, figures, tables, math, and text lines before compile                     |
| **Trace-based post-processing**  | `process_aux_new/` parses `.aux`, computes bboxes, converts LaTeX sp → PDF coordinates, assigns reading order |
| **Single compile pass**          | Standard `pdflatex` + `bibtex`; no second-pass PDF image analysis                                              |

### What we deliberately avoid

| Approach                                                                                                                                   | Why we avoid it                                                       |
| ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| **PDF parser alignment** (PubLayNet, DocBank, S2ORC)                                                                                 | Parser errors propagate into labels; hard to fix at scale             |
| **LaTeX Rainbow-style color tagging + PDF post-processing**                                                                          | Requires painting PDF pages and recovering boxes from raster data     |
| **Pure regex LaTeX parsers** ([latex2json](https://github.com/mrlooi/latex2json), [LatexForLLM](https://github.com/ansingh16/LatexForLLM)) | Good for semantics/tokens, but do not recover physical layout         |
| **Vision-only annotation**                                                                                                           | Expensive, inconsistent, and unnecessary when TeX source is available |

### How this repo maps to the paper

The AAAI paper describes two instrumentation modules. This codebase implements them as follows:

| Paper module                             | Role                                                                                           | Code location                                                               |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| **NET** (Non-Text Element Tracker) | Track titles, headings, figures, tables, captions, math via `\fbox` / `\zlabel` / `zref` | `latex_marker/latex_{meta,heading,figure,table,math,algorithm}_marker.py` |
| **TLT** (Text-Line Tracker)        | Hook `lineno`'s `\MakeLineNo` to record per-line baselines, columns, and paragraph IDs     | `latex_marker/latex_preamble_marker.py`                                   |
| **Post-compilation extraction**    | Parse `.aux`, compute bboxes, merge lines, assign order                                      | `process_aux_new/`                                                        |
| **Compilation**                    | Run `pdflatex` + `bibtex`, collect artifacts                                               | `process_tex/latex_compiler2.py`                                          |

---

## Project Status

This is an **early open-source release** of the annotation pipeline described in the paper. It is a working research prototype, not a production SDK.

**Known limitations (non-exhaustive):**

- Instrumentation relies on regex and package hooks—unusual macros, custom document classes, or heavily obfuscated LaTeX may fail silently or produce incomplete boxes.
- Multi-file projects are supported via `\input` inlining, but complex build systems (Makefile, `latexmk`, custom class paths) are not handled automatically.
- Reading-order reconstruction uses line-number heuristics

**We welcome collaboration** from anyone interested in the compiler-native layout direction, including better instrumentation strategies, robustness across document classes, LuaTeX/XeTeX support, or integration with tagged-PDF / PDF/UA pipelines. Please open an issue or reach out via the contact on the [AAAI paper page](https://ojs.aaai.org/index.php/AAAI/article/view/40349).

---

## Pipeline Overview

```
main.tex
   │
   ▼
latex_marker/         Inline \input, inject NET + TLT hooks
   │                   → paper.tex, paper_marked.tex
   ▼
process_tex/          pdflatex + bibtex
   │                   → paper.pdf, paper.aux  (layout metadata in .aux)
   ▼
process_aux_new/      Parse traces → bboxes + reading order (JSON)
   │
   ▼
visualizer.py         Overlay bboxes on PDF (debug / QA only)
```

The visualizer is for **human verification** — it is not part of the annotation pipeline. Layout labels come entirely from compiler output.

---

## Requirements

### Python

- Python 3.8+

```bash
pip install -r requirements.txt
```

### TeX compiler (required)

The pipeline runs `pdflatex` + `bibtex` inside **Linux/WSL**. Windows-native TeX is optional and not used by the shell scripts.

| Tool          | Purpose                                                 |
| ------------- | ------------------------------------------------------- |
| `pdflatex`  | Compile marked LaTeX to PDF                             |
| `bibtex`    | Resolve bibliography references                         |
| `kpsewhich` | Detect whether required `.sty` packages are installed |

**Required LaTeX packages** (injected by `latex_preamble_marker.py`):

| `.sty` package                                                                  | Debian/Ubuntu package (typical) |
| --------------------------------------------------------------------------------- | ------------------------------- |
| `zref-savepos`, `zref-user`                                                   | `texlive-latex-extra`         |
| `lineno`                                                                        | `texlive-latex-extra`         |
| `empheq`                                                                        | `texlive-science`             |
| `adjustbox`, `changepage`, `framed`, `layouts`, `caption`, `etoolbox` | `texlive-latex-extra`         |

#### Tested environment

| Item                           | Value                                                   |
| ------------------------------ | ------------------------------------------------------- |
| OS                             | WSL2, Ubuntu 22.04.5 LTS (Jammy)                        |
| TeX distribution               | TeX Live 2022/dev/Debian (APT packages)                 |
| `pdflatex`                   | `/usr/bin/pdflatex` — pdfTeX 3.141592653-2.6-1.40.22 |
| `bibtex`                     | `/usr/bin/bibtex` — BibTeX 0.99d                     |
| `kpsewhich`                  | `/usr/bin/kpsewhich` — kpathsea 6.3.4/dev            |
| TeX tree                       | `/usr/share/texlive/texmf-dist`                       |
| All required `.sty` packages | Present                                                 |

> **Note:** On Debian/Ubuntu, TeX Live is managed by `apt`, not `tlmgr`. Running `tlmgr install ...` may fail with "usermode" errors — use `apt` instead.

#### Install on WSL2 / Ubuntu

```bash
sudo apt-get update
sudo apt-get install -y \
  texlive-latex-base \
  texlive-latex-extra \
  texlive-fonts-recommended \
  texlive-fonts-extra \
  texlive-science \
  texlive-publishers \
  texlive-bibtex-extra
```

#### Verify installation

```bash
for cmd in pdflatex bibtex kpsewhich; do
  printf "%-12s -> " "$cmd"
  which "$cmd" 2>/dev/null || echo "NOT FOUND"
done

pdflatex --version | head -1

for pkg in zref-savepos zref-user lineno empheq adjustbox changepage framed layouts caption etoolbox; do
  path=$(kpsewhich "${pkg}.sty" 2>/dev/null)
  [ -n "$path" ] && echo "OK  $pkg" || echo "MISSING  $pkg"
done
```

Expected: all tools found, no `MISSING` packages.

#### Other platforms

- **macOS:** [MacTeX](https://tug.org/mactex/) or `brew install --cask mactex`
- **Upstream TeX Live:** `tlmgr install collection-latexextra collection-fontsrecommended collection-science`

Only `pdflatex` is required; `xelatex` / `lualatex` are not used.

---

## Quick Start

Place a paper under `data/papers/<paper_id>/` with its main `.tex` file:

```bash
# Full pipeline with paragraph-level text merging
bash run_pipeline_new2.sh data/papers/<paper_id>/main.tex

# Pipeline without text merging (line-level output)
bash annotate.sh data/papers/<paper_id>/main.tex

# Skip marking if paper_marked.tex already exists
bash run_pipeline_new2.sh data/papers/<paper_id>/main.tex --skip-marking
```

### Outputs

| Path                                  | Description                                        |
| ------------------------------------- | -------------------------------------------------- |
| `data/papers/<id>/paper.tex`        | Inlined, comment-stripped source                   |
| `data/papers/<id>/paper_marked.tex` | Instrumented source (NET + TLT)                    |
| `output/<id>/paper.pdf`             | Compiled PDF                                       |
| `output/<id>/paper.aux`             | Compiler trace with layout metadata                |
| `output/<id>/preprocessed.json`     | Parsed AUX elements                                |
| `output/<id>/output.json`           | Final layout JSON (bboxes + order)                 |
| `output/<id>/output_merged.json`    | Paragraph-merged layout (`run_pipeline_new2.sh`) |
| `visualizations/<id>/`              | Bbox overlay images (optional QA)                  |

---

## Module Reference

### `latex_marker/` — LaTeX instrumentation (NET + TLT)

| File                          | Role                                                  |
| ----------------------------- | ----------------------------------------------------- |
| `latex_marker.py`           | Main entry: inline `\input`, apply all markers      |
| `latex_preamble_marker.py`  | TLT:`lineno` hooks, `zref`, meta dimension labels |
| `latex_meta_marker.py`      | NET: title, abstract, footnote                        |
| `latex_figure_marker.py`    | NET: figure environments and captions                 |
| `latex_table_marker.py`     | NET: table environments and captions                  |
| `latex_algorithm_marker.py` | NET: algorithm blocks                                 |
| `latex_math_marker.py`      | NET: boxed `empheq` for display math                |
| `latex_heading_marker.py`   | NET: section headings                                 |

```bash
python -m latex_marker.latex_marker data/papers/my_paper/main.tex
```

### `process_tex/` — Compilation

```bash
python process_tex/latex_compiler2.py data/papers/my_paper/paper_marked.tex --clean
```

### `process_aux_new/` — Trace parsing and layout extraction

```bash
python -m process_aux_new.aux_preprocessor output/my_paper/paper.aux output/my_paper/preprocessed.json
python -m process_aux_new.processor output/my_paper/preprocessed.json output/my_paper/output.json
python -m process_aux_new.merge_text output/my_paper/output.json output/my_paper/output_merged.json
python process_aux_new/visualizer.py output/my_paper/paper.pdf output/my_paper/output.json --output-dir visualizations/my_paper
```

---

## Output JSON Format

```json
{
  "meta": {
    "column_width": 252.0,
    "text_width": 516.0,
    "line_height": 12.0
  },
  "elements": {
    "1": [
      {
        "type": "title",
        "bbox": [x1, y1, x2, y2],
        "page": 1,
        "order": 1,
        "start_line": 42,
        "end_line": 42
      }
    ]
  }
}
```

- **bbox** — LaTeX scaled points (sp); 1 pt = 65536 sp.
- **order** — reading order within each page.
- **type** — element category (`text`, `heading`, `figure`, `table`, `math`, `reference`, etc.).

---

## Project Structure

```
Latex2Layout-Core/
├── latex_marker/          # NET + TLT source instrumentation
├── process_tex/           # pdflatex compilation
├── process_aux_new/       # .aux trace parsing and layout extraction
├── annotate.sh            # Pipeline without text merging
├── run_pipeline_new2.sh   # Full pipeline with text merging
├── Latex2Layout.pdf       # AAAI 2026 paper
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Citation

If you use this code, please cite:

```bibtex
@inproceedings{han2026latex2layout,
  title     = {{LaTeX2Layout}: High-Fidelity, Scalable Document Layout Annotation Pipeline for Layout Detection},
  author    = {Han, Feijiang and Wang, Zelong and Wang, Bowen and Liu, Xinxin and Cheung, Skyler and Rao, Delip and Callison-Burch, Chris and Ungar, Lyle},
  booktitle = {Proceedings of the AAAI Conference on Artificial Intelligence},
  volume    = {40},
  number    = {37},
  pages     = {30907--30915},
  year      = {2026},
  url       = {https://ojs.aaai.org/index.php/AAAI/article/view/40349},
  doi       = {10.1609/aaai.v40i37.40349}
}
```

Paper: [https://ojs.aaai.org/index.php/AAAI/article/view/40349](https://ojs.aaai.org/index.php/AAAI/article/view/40349)

---

## License

This project is released under the [MIT License](LICENSE). 