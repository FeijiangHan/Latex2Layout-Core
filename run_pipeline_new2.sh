#!/bin/bash
# Latex2Layout full pipeline with text merging.
#
# Author: Feijiang Han
# Copyright (c) 2026

set -euo pipefail

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
    echo "Usage: $0 <tex_file> [--skip-marking]"
    echo "Example: $0 data/papers/arXiv-2401.04925v4/acl_latex.tex"
    echo "         $0 data/papers/arXiv-2401.04925v4/acl_latex.tex --skip-marking"
    exit 1
fi

TEX_FILE=$1
TEX_DIR=$(dirname "$TEX_FILE")
BASE_NAME=$(basename "$TEX_DIR")
OUTPUT_DIR="output/$BASE_NAME"
MARKED_TEX="${TEX_DIR}/paper_marked.tex"

echo "Input TeX file: $TEX_FILE"
echo "Output directory: $OUTPUT_DIR"

mkdir -p "$OUTPUT_DIR"
mkdir -p "visualizations/$BASE_NAME"

if [ "${2:-}" == "--skip-marking" ]; then
    if [ ! -f "$MARKED_TEX" ]; then
        echo "Error: $MARKED_TEX not found; cannot skip marking."
        exit 1
    fi
    echo "Skipping marking step."
else
    echo "Step 1: Marking LaTeX source..."
    python3 -m latex_marker.latex_marker "$TEX_FILE"
fi

echo ""
echo "Step 2: Compiling marked LaTeX..."
python3 process_tex/latex_compiler2.py "$MARKED_TEX" --clean

echo ""
echo "Step 3: Preprocessing AUX file..."
python3 -m process_aux_new.aux_preprocessor "$OUTPUT_DIR/paper.aux" "$OUTPUT_DIR/preprocessed.json"

echo ""
echo "Step 4: Computing layout bboxes and reading order..."
python3 -m process_aux_new.processor "$OUTPUT_DIR/preprocessed.json" "$OUTPUT_DIR/output.json"

echo ""
echo "Step 5: Merging text lines..."
python3 -m process_aux_new.merge_text "$OUTPUT_DIR/output.json" "$OUTPUT_DIR/output_merged.json"

echo ""
echo "Step 6: Visualizing bounding boxes..."
python3 process_aux_new/visualizer.py "$OUTPUT_DIR/paper.pdf" \
    "$OUTPUT_DIR/output_merged.json" \
    --output-dir "visualizations/$BASE_NAME" \
    --dpi 72

echo ""
echo "Done."
