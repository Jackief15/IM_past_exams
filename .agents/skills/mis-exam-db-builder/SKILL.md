---
name: mis-exam-db-builder
description: >-
  Validates transcribed MIS graduate past exam LaTeX files under tex/<學校>/,
  parses every question and its multi-unit labels into a structured SQLite +
  JSON database (db/exams.sqlite, db/questions.json), generates stats reports
  and the dedicated unclear-figures report (reports/unclear_figures.md), audits
  or repairs multi-unit labels via subagents, and exports filtered exams by
  year, school, subject (MIS/ITC/DS), unit, or question type into compilable
  LaTeX/PDF via scripts/export_exam.py. Use this skill whenever the user asks
  to validate .tex files, build/update the exam database, audit unit labels,
  list unclear figures, or filter and export exam papers (建立考古題資料庫 /
  單元分類稽核 / 無法辨識圖表清單 / 條件篩選出題).
---

# MIS Graduate Exam Database Builder (`mis-exam-db-builder`)

Use this skill for **Stage 2** of the MIS graduate past exam pipeline: validating `tex/<學校>/*.tex` files (created by `mis-exam-transcriber`), building the queryable **SQLite + JSON database** (`db/exams.sqlite`, `db/questions.json`), generating the dedicated **unclear-figures Markdown report** (`reports/unclear_figures.md`), auditing multi-unit labels, and exporting filtered `.tex` / `.pdf` exam sheets via `scripts/export_exam.py`.

---

## Directory Layout Convention

```text
資管所考古題/
├── pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf    # Original past exam PDFs
├── tex/<學校>/<學校代碼>_<年度>_<考科>.tex    # Transcribed LaTeX fragments (Stage 1, Single Source of Truth)
├── solutions/<學校>/<exam_id>_sol.json       # Full worked solutions JSON (Stage 3, Single Source of Truth)
├── mock_exams/                               # Generated mock exams (.tex/.pdf/_blueprint.json/_sol.tex) (Stage 4)
├── db/                                       # Generated database artifacts (Stage 2 & 3)
│   ├── exams.sqlite                          # Normalized SQLite DB + FTS5 + solutions table
│   ├── questions.json                        # Portable UTF-8 JSON question bank
│   ├── solutions.json                        # Portable UTF-8 JSON solutions export (Stage 3)
│   └── stats_report.md                       # School/year/subject/unit coverage & audit summary
├── reports/
│   └── unclear_figures.md                    # Dedicated Markdown list of all \unclearfig entries
├── output/                                   # Filtered & assembled exam sheets (.tex / .pdf)
├── scripts/
│   ├── build_exam_db.py                      # Validate tex/ & build DB + reports/unclear_figures.md
│   ├── export_exam.py                        # Filter by year/school/subject/unit/type & export .tex/.pdf
│   └── build_solution_db.py                  # Validate solutions/ & import into db/exams.sqlite
└── prompts/                                  # Ready-to-use prompts for Stages 1–4
```

---

## Step 1: Validate All `.tex` Files Under `tex/`

Run the deterministic Python validator (pure standard library):

```bash
python3 scripts/build_exam_db.py
```

The validator checks every `tex/<學校>/*.tex`:
1. **Filename & 6-Argument Tag Consistency**:
   - Filename matches `^([A-Z0-9]+)_(\d{3})_(MIS|ITC|DS)\.tex$`.
   - Every `\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}\end{examtag}` matches its path's `(year, school, subject)` and unique, consecutive Roman section format starting with I (`I-3`, `II-2`, ...) exactly.
   - Every `examtag` is immediately followed by a balanced, non-empty `\begin{exercise}...\end{exercise}` block (outside `lstlisting` verbatim blocks).
2. **Controlled Vocabularies**:
   - `<考科>` in `{'MIS', 'ITC', 'DS'}`.
   - `<題型>` in `{'選擇題', '簡答（申論）題', '程式題', '題組'}`.
   - Every unit in `<單元1, 單元2>` (split by `, `) exists verbatim in the **64-unit whitelist** from [../mis-exam-transcriber/references/curriculum_units.md](../mis-exam-transcriber/references/curriculum_units.md), has no duplicates, and is sorted in canonical textbook order (`MIS` → `ITC` → `DS`, then chapter order).
3. **Quality & Leak Checks**:
   - Flags leaked point allocations (`(6%)`, `(10 pts)`, `[40%, 4% each]`, `占 XX 分`), leaked answer headers, or standalone `\documentclass` preamble commands.
   - Flags cross-subject unit tags (e.g., an `ITC` exam tagged with a `DS` unit) and all 4-unit questions for review. More than 4 units is an error. A confirmed `% [Audit-OK]` on the immediately preceding line clears only unit flags.
   - `% [DB-Exclude] <reason>` in the comment lines directly above an `examtag` keeps that block in `.tex` (still validated, still exported by `--from-tex`) but out of SQLite and JSON. Question IDs of the other blocks do not shift. Excluded blocks are listed in `db/stats_report.md`. A missing reason or a misplaced marker is an error. Currently used for statistics questions, see `AGENTS.md`.
   - Validate balanced dollar delimiters and two nonempty `\unclearfig` arguments outside comments and code. Track missing text via `% TODO-TEXT:` separately. See `AGENTS.md` for stamp and section rules.
4. **Halt on Hard Errors**:
   - Fix any reported `error` lines in the source `.tex` file before proceeding to build.

---

## Step 2: Build `db/exams.sqlite`, `db/questions.json`, `db/stats_report.md`, and `reports/unclear_figures.md`

Read [references/db_schema.md](./references/db_schema.md) for the exact SQLite DDL and JSON schema, then run:

```bash
python3 scripts/build_exam_db.py --build
```

What `--build` does:
1. Creates a staged SQLite database, populates `exams`, `questions`, `units` (all 64 units with codes & English titles), `question_units` (many-to-many multi-unit mapping), and `questions_fts` (FTS5 index).
2. **Preserves existing `solutions` rows** (if `db/exams.sqlite` already has imported solutions from Stage 3 whose `question_id` still exists, they are automatically carried over without data loss!).
3. Runs `PRAGMA foreign_key_check` and FTS5 integrity check, then atomically replaces `db/exams.sqlite`.
4. Exports `db/questions.json` (UTF-8, `ensure_ascii=False, indent=2`).
5. Generates `db/stats_report.md` (progress by school / year / subject, counts by question type, all 64 units' question counts, cross-subject audit table, TikZ spot-check list).
6. **Generates `reports/unclear_figures.md`**: extracts every `\unclearfig{<location>}{<description>}` occurrence across all `tex/` files into a clean Markdown checklist table (including `question_id`, school, year, subject, PDF & page, original Q#, `.tex` line reference, reason/description, and manual resolution checkbox `[ ]`).

---

## Step 3: Multi-Unit Classification & Labelling Audit Workflow

When classifying unlabelled questions or auditing unit tags in bulk:

1. **Query Audit Candidates** from `db/exams.sqlite`:
   - Cross-subject unit assignments (`qu.unit_subject != e.subject`).
   - Questions with 4 units or ambiguous/overlapping domains (e.g., AI security, database/BI, network/security, ITC vs DS algorithms).
   - Unverified questions (`audit_status = 'unverified'`).
2. **Dispatch Parallel Subagents** (15–25 questions per subagent, or 1–2 exams per subagent):
   - Provide [../mis-exam-transcriber/references/curriculum_units.md](../mis-exam-transcriber/references/curriculum_units.md) and each question's `question_id`, `subject`, `original_qnum`, and `latex_body`.
   - Ask each subagent to verify whether 1–3 units (up to 4 after review for composite groups, fill-ins and matching tasks) accurately cover every tested concept (adding secondary units if a multi-concept question was under-tagged, or pruning incidental tags), returning exact whitelist unit names in canonical order + 1-line rationale.
3. **Write Back to `.tex` & Rebuild**:
   - Update `\begin{examtag}` directly in `tex/<學校>/*.tex` (keeping `.tex` as **Single Source of Truth**!).
   - Re-run `python3 scripts/build_exam_db.py --build` to refresh `db/exams.sqlite`, `db/questions.json`, `db/stats_report.md`, and `reports/unclear_figures.md`.

---

For Stage 2.5, use `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` after each edit. Only the coordinator rebuilds at the end of a batch.

## Step 4: Filter & Export Custom Exam Papers (`scripts/export_exam.py`)

Use `scripts/export_exam.py` (0 tokens, instant generation) to filter the database by **year, school, subject (`MIS`/`ITC`/`DS`), unit, question type, or keyword** and export a compilable `.tex` and `.pdf` under `output/`:

```bash
# Inspect available schools, years, subjects, question types, and unit counts
python3 scripts/export_exam.py --list-filters

# Preview matching questions without writing files
python3 scripts/export_exam.py --years 112-115 --schools 成功大學,政治大學 --subjects MIS --dry-run

# Filter & compile PDF (e.g., 112-115 成大+政大 MIS 資安與 AI 專題卷)
python3 scripts/export_exam.py \
  --years 112-115 \
  --schools 成功大學,政治大學 \
  --subjects MIS \
  --units 資訊安全與系統控制,知識管理與人工智慧應用 \
  --no-unclear-fig \
  --compile \
  -o output/MIS_資安與AI精選.tex

# Export with full worked solutions (once Stage 3 solutions are in db/exams.sqlite)
python3 scripts/export_exam.py \
  --schools 成功大學 --years 114 --subjects DS \
  --with-solutions --compile \
  -o output/NCKU_114_DS_含詳解.tex
```
