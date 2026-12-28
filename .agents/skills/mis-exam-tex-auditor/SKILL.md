---
name: mis-exam-tex-auditor
description: >-
  Audits and repairs transcribed MIS graduate past exam LaTeX files under
  tex/<學校>/ against their original scanned PDFs under pdf/<學校>/ across six
  dimensions: page-by-page textual/math/code/schema fidelity, unified Roman
  section-question numbering (I-3, II-2) & 4 canonical question types, multi-unit
  curriculum labels, compiled TikZ visual verification, \unclearfig review or
  recovery, and xelatex compilation checks. Stamps verified .tex headers with
  % Audited: so build_exam_db.py persists audit_status='verified' across rebuilds
  and enables resumable multi-agent batch auditing. Use whenever the user asks to
  audit, proofread, double-check, or verify transcribed .tex exams
  (稽核 tex 轉錄結果 / 核對原卷 PDF / 校對 TikZ 與單元標籤).
---

# MIS Graduate Exam `.tex` Transcription Auditor (`mis-exam-tex-auditor`)

Use this skill whenever reviewing, proofreading, or auditing already-transcribed `tex/<學校>/<學校代碼>_<年度>_<考科>.tex` files against their original scanned `pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf` files.

**Golden Rule**: `tex/<學校>/*.tex` is the **Single Source of Truth**. Fix every confirmed defect directly in the `.tex` file, stamp its header with `% Audited: ...`, and rebuild the database via `python3 scripts/build_exam_db.py --build`.

---

## Step 1: Select Target Exams & Skip Already-Audited Files

1. To see which `.tex` files have NOT been audited yet, run:
   ```bash
   python3 scripts/build_exam_db.py --list-unaudited
   ```
2. **Resumable Batch Rule**: Unless the user explicitly asks to re-audit an already-verified file, **skip** any `.tex` file with one valid dated stamp in its opening comment block as confirmed by `--list-unaudited` (allowing Antigravity, Claude Code, and Codex to audit in parallel or across sessions without duplicating work).
3. Before auditing, read:
   - [../mis-exam-transcriber/references/curriculum_units.md](../mis-exam-transcriber/references/curriculum_units.md) (64-unit whitelist & disambiguation guide)
   - Target `tex/<學校>/<exam_id>.tex`
   - Target `pdf/<學校>/<exam_id>.pdf` (**visually — NEVER text-only extraction**)

---

## Step 2: Mandatory Visual Inspection of Original PDF

Most exam PDFs under `pdf/` are scanned images with no OCR layer:
- **Antigravity (`read_file`) / Claude Code (`Read`)**: Read every page of `pdf/<學校>/<exam_id>.pdf` directly with native multimodal vision.
- **Codex / CLI agents without native multimodal PDF rendering**: Render every page to 200 DPI PNGs first:
  ```bash
  bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh "pdf/<學校>/<exam_id>.pdf"
  ```
  Visually inspect all `/tmp/mis_exam_pages/<exam_id>/page_*.png` files side by side with the `.tex` file, and delete `/tmp/mis_exam_pages/<exam_id>` when finished.

---

## Step 3: Six-Dimension Audit Checklist (Check Every Single Question!)

Walk through the PDF from Page 1 to the last page and verify all 6 dimensions:

### Dimension 1 — Completeness & Text/Math/Code/Schema Fidelity (漏題與內容校對)
- **Zero Missing Items**: Confirm total question count, every sub-question (`a., b., c.`, `1.1–1.3`, `甲、乙、丙`), every MCQ option (`(a)–(f)`, `A.–E.`), every hint, and every worked example (`Example 1`, `Example 2`) matches the PDF.
- **Bilingual Fidelity**: Original English stays exact English (fix OCR typos like `l` vs `1`, `O` vs `0`, `rn` vs `m`); Traditional Chinese stays exact Traditional Chinese.
- **Math & Complexity Accuracy**: Verify exponents (`n^2`, `2^{h+1}-1`), subscripts (`x_i`, `c_{ij}`), fractions, floors/ceilings, set operators, asymptotic symbols (`O`, `\Omega`, `\Theta`, `\omega`), and inequalities (`<` vs `\le`, `>` vs `\ge`, `=` vs `==`).
- **Code Blocks (`lstlisting`)**: Check exact operators (`=`, `==`, `!=`, `<=`, `++`, `*`, `/`, `%`), indentation, loop bounds, variable names, and return values. Never put unescaped Chinese inside `lstlisting` (may drop glyphs in `xeCJK`; keep code ASCII or move Chinese notes outside `lstlisting`).
- **Relational DB Schemas & Tables**: Verify every underlined primary key in the PDF is wrapped in `\pk{...}`, every attribute name matches spelling/case, and every table row/column matches the PDF.
- **Zero Leaked Rubrics / Answers**: Confirm no leftover point labels (`(4%)`, `(10 pts)`, `[40%]`, `占 20 分`), page footers (`第 2 頁，共 5 頁`), or attached answers remain.

Follow `AGENTS.md` for question-type precedence. Check that essential instructions are preserved in the correct Roman section and shared-schema questions remain grouped.

### Dimension 2 — Unified `<大題-題號>` & 4 Canonical Question Types
- Verify `\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}`:
  - `<考科>` matches filename (`MIS`, `ITC`, `DS`).
  - `<題型>` is one of the **4 canonical types**:
    - `選擇題` (both single-choice and multiple-select, plus simple True/False without a required explanation)
    - `簡答（申論）題` (short-answer, essay, fill-in with `\blank`, calculation, tree/graph/ERD/UML drawing, proof)
    - `程式題` (code tracing, coding/algorithm implementation, SQL query writing, debugging)
    - `題組` (shared stem/figure/schema with multiple sub-questions grouped in one block)
  - `<大題-題號>` follows sequential Roman numeral format (`I-1`, `II-3`, `III-2`, `IV-a`, ...) faithfully reflecting the PDF's actual section breaks (single-section exams use `I-1..I-N`; no duplicate `<大題-題號>` within one exam).

### Dimension 3 — Multi-Unit Classification Quality (一題多單元複核)
- Check every question against `curriculum_units.md` (64-unit whitelist):
  - Does a multi-concept question (e.g., AI security, two-stack queue amortized analysis, SQL + normalization, graph counting) have ALL primary tested units tagged (typically 1–3 units; up to 4 for multi-topic groups, fill-in or matching bundles, always review 4 and reject 5 or more)?
  - Are there any incidental/over-tagged units that should be pruned?
  - Are cross-subject tags (`unit_subject != exam_subject`) genuinely justified (e.g., an `ITC` exam specifically testing `動態規劃` or `紅黑樹與平衡搜尋樹`), or should they map to the exam's own subject unit per the Disambiguation Guide?
  - Are multiple units separated by `, ` and sorted in canonical order (`MIS` → `ITC` → `DS`, then chapter order)?

### Dimension 4 — TikZ Visual Accuracy Audit (編譯後比對原圖！)
For EVERY question containing `\begin{tikzpicture}`:
1. Compile the exam to a temporary PDF (see Dimension 6 below) and **visually inspect the rendered TikZ page** (via `read_file` on the compiled PDF, or Ghostscript PNGs for Codex) side-by-side with the original scanned PDF!
2. Verify:
   - **Trees (BST/Heap/AVL/RB/B-Tree)**: Exact node values, exact left vs. right child placement, Red vs. Black styling, null/missing children.
   - **Graphs**: Exact vertex labels, directed vs. undirected arrows, arrow direction (`u -> v` vs `v -> u`), edge weights, and no overlapping labels.
   - **UML / ERD / Circuits / Memory Layouts**: Exact cardinality/multiplicity (`1`, `*`, `0..*`), inheritance arrow shape (`open Triangle`), attributes/methods, no text clipping or box overflow.
3. Also verify NO diagram from the PDF was silently omitted (every figure in the PDF must be either redrawn in TikZ or explicitly annotated with `\unclearfig`).

### Dimension 5 — `\unclearfig` Review & Recovery
- For any `\unclearfig{...}{...}` in the `.tex` file, re-inspect the original PDF page carefully:
  - If you CAN clearly read all labels/edges/values now, **replace `\unclearfig` with a clean TikZ redraw** (`% [TikZ Redraw] Source: ...`) and remove `% TODO-FIG`.
  - If it is genuinely illegible, watermark-obscured, or unsuitable for TikZ, verify the `\unclearfig` location (`<PDF> (Page P, QN)`) and description are accurate and specific.

### Dimension 6 — Static Validation & `xelatex` Compile Gate
After applying all fixes to `tex/<學校>/<exam_id>.tex`:
1. Validate and compile the current source fragment in original order. Repeat after each edit. This command never reads the SQLite snapshot.
   ```bash
   python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" \
     --compile -o /tmp/audit_<exam_id>.tex
   ```
2. Require exit code 0. Compare **every** rendered TikZ figure, complex table and code listing with the scan. Remove temporary files after review. Do not stamp partial audits or unresolved `% TODO-TEXT:` entries. Remove outdated stamps when editing previously audited material.

---

## Step 4: Stamp `% Audited:` Header & Record Audit Summary

Once ALL 6 dimensions pass with 0 errors on `tex/<學校>/<exam_id>.tex`:

1. Add (or update) the standardized audit stamp line in the file header comment block (right below `% Source: ...`):
   ```latex
   % =========================================================================
   % File: NCKU_114_DS.tex
   % Source: pdf/成功大學/NCKU_114_DS.pdf
   % Audited: 2026-12-24 | <Agent/Model Name> | PDF+TikZ+Compile verified
   % =========================================================================
   ```
   - `scripts/build_exam_db.py` automatically detects `% Audited:` in the header and sets `audit_status = 'verified'` in `db/exams.sqlite` for every question in that file that has no unresolved audit flags (e.g. `\unclearfig` or unacknowledged cross-subject review).
   - If a question intentionally carries a valid cross-subject unit (e.g., `NCCU_114_ITC__08` testing `基礎圖形演算法`) or has been verified despite having 4 units in a multi-topic group, fill-in or matching bundle, place `% [Audit-OK]` on the line immediately above `\begin{examtag}` so `build_exam_db.py` clears the unit review. This alone never certifies the file or clears `\unclearfig`.

2. For batch work, only the coordinator rebuilds after all workers finish. Rebuild so `db/exams.sqlite`, `db/questions.json`, `db/stats_report.md`, and `reports/unclear_figures.md` reflect the verified status:
   ```bash
   python3 scripts/build_exam_db.py --build
   ```

3. Report back to the user / coordinator with a concise table:
   - Audited exam(s) & question count verified
   - Defects found & fixed (categorized by: 漏題/漏字、數學/程式/主鍵、大題題號/題型、單元標籤、TikZ/圖表、編譯修復)
   - Remaining `\unclearfig` items (if any)
   - Confirmation that `build_exam_db.py` passed with 0 errors and `xelatex` compiled cleanly.
