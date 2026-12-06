#!/usr/bin/env bash
# Render a PDF exam into 200 DPI PNG pages for visual inspection by CLI agents
# that do not natively render PDF pages (e.g., Codex CLI).
#
# Usage:
#   bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh <pdf_path> [out_dir]
#
# Outputs the list of generated PNG paths (one per line).
# Remember to remove the temporary output directory after finishing transcription.

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <pdf_path> [out_dir]" >&2
    exit 1
fi

PDF_PATH="$1"
if [[ ! -f "$PDF_PATH" ]]; then
    echo "Error: PDF not found: $PDF_PATH" >&2
    exit 1
fi

STEM="$(basename "$PDF_PATH" .pdf)"
OUT_DIR="${2:-/tmp/mis_exam_pages/${STEM}}"
mkdir -p "$OUT_DIR"
rm -f "$OUT_DIR"/page_*.png

GS_BIN="$(command -v gs || echo /usr/local/bin/gs)"
if [[ ! -x "$GS_BIN" ]]; then
    echo "Error: Ghostscript (gs) not found." >&2
    exit 1
fi

"$GS_BIN" \
    -q -dSAFER -dBATCH -dNOPAUSE \
    -sDEVICE=png16m -r200 \
    -dTextAlphaBits=4 -dGraphicsAlphaBits=4 \
    -sOutputFile="$OUT_DIR/page_%02d.png" \
    "$PDF_PATH"

ls -1 "$OUT_DIR"/page_*.png
