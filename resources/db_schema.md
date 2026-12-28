# MIS Graduate Exam Database Schema (`db/exams.sqlite` & `db/questions.json`)

This document defines the exact SQLite relational schema, JSON export format, and common SQL queries used by `mis-exam-db-builder` and `scripts/build_exam_db.py`.

---

## 1. SQLite Schema (`db/exams.sqlite`)

```sql
PRAGMA foreign_keys = ON;

-- 1. Exam-level metadata (1 row per transcribed .tex exam)
CREATE TABLE IF NOT EXISTS exams (
    exam_id          TEXT PRIMARY KEY,  -- e.g. 'NCKU_114_MIS', 'NCCU_114_ITC_IM', 'NCCU_114_ITC_TECH'
    school_code      TEXT NOT NULL,     -- e.g. 'NCKU', 'NCCU'
    school           TEXT NOT NULL,     -- e.g. '成功大學', '政治大學'
    year             INTEGER NOT NULL,  -- 3-digit ROC year, e.g. 110..115
    subject          TEXT NOT NULL CHECK (subject IN ('MIS', 'ITC', 'DS')),
    exam_group       TEXT NOT NULL DEFAULT '', -- optional division/track label, e.g. '資管組', '科技組'
    pdf_path         TEXT NOT NULL,     -- relative path: 'pdf/成功大學/NCKU_114_MIS.pdf'
    tex_path         TEXT NOT NULL,     -- relative path: 'tex/成功大學/NCKU_114_MIS.tex'
    reference_notes  TEXT NOT NULL DEFAULT '', -- exam-wide notes/instructions if retained
    question_count   INTEGER NOT NULL DEFAULT 0,
    updated_at       TEXT NOT NULL      -- ISO-8601 UTC timestamp
);

-- 2. Question-level table (1 row per \begin{examtag} + \begin{exercise} block)
CREATE TABLE IF NOT EXISTS questions (
    question_id      TEXT PRIMARY KEY,  -- e.g. 'NCKU_114_MIS__01'
    exam_id          TEXT NOT NULL REFERENCES exams(exam_id) ON DELETE CASCADE,
    seq_in_exam      INTEGER NOT NULL,  -- 1, 2, 3, ... (original order in exam)
    question_type    TEXT NOT NULL CHECK (question_type IN (
                         '選擇題', '簡答（申論）題', '程式題', '題組'
                     )),
    section_num      TEXT NOT NULL,     -- unified Roman section numeral: 'I', 'II', 'III', 'IV', ...
    section_instructions TEXT NOT NULL DEFAULT '', -- source heading for this Roman section
    question_num     TEXT NOT NULL,     -- question number within section: '1', '3', 'a', ...
    original_qnum    TEXT NOT NULL,     -- unified '<大題>-<題號>' label: 'I-3', 'II-2', 'III-1', ...
    problem_label    TEXT NOT NULL,     -- '<學校>-<年度>-<考科>[（<組別>）]-<大題>-<題號>', e.g. '成功大學-114-ITC-I-1'
    latex_body       TEXT NOT NULL,     -- exact LaTeX inside \begin{exercise}...\end{exercise}
    plain_text       TEXT NOT NULL,     -- lightly stripped text for FTS5 & keyword search
    has_tikz         INTEGER NOT NULL DEFAULT 0 CHECK (has_tikz IN (0, 1)),
    has_unclear_fig  INTEGER NOT NULL DEFAULT 0 CHECK (has_unclear_fig IN (0, 1)),
    unclear_fig_json TEXT NOT NULL DEFAULT '[]', -- JSON list of {"location": "...", "description": "..."}
    has_table        INTEGER NOT NULL DEFAULT 0 CHECK (has_table IN (0, 1)),
    has_code         INTEGER NOT NULL DEFAULT 0 CHECK (has_code IN (0, 1)),
    unit_label_raw   TEXT NOT NULL,     -- original ', '-separated unit string from examtag
    source_line      INTEGER NOT NULL DEFAULT 1, -- line number in tex_path for audit/unclear_figures.md
    audit_status     TEXT NOT NULL DEFAULT 'unverified'
                     CHECK (audit_status IN ('unverified', 'verified', 'flagged')),
    audit_note       TEXT NOT NULL DEFAULT ''
);

-- 3. Controlled textbook units table (64 canonical units across MIS, ITC, DS)
CREATE TABLE IF NOT EXISTS units (
    unit_name        TEXT PRIMARY KEY,  -- exact Traditional Chinese sub-heading
    unit_code        TEXT NOT NULL UNIQUE, -- e.g. 'MIS-01', 'ITC-03', 'DS-14', 'DS-APP'
    subject          TEXT NOT NULL CHECK (subject IN ('MIS', 'ITC', 'DS')),
    english_title    TEXT NOT NULL,     -- original textbook chapter title from TOC
    sort_order       INTEGER NOT NULL   -- canonical global order 1..64
);

-- 4. Many-to-many question <-> unit mapping (supports multiple units per question)
CREATE TABLE IF NOT EXISTS question_units (
    question_id      TEXT NOT NULL REFERENCES questions(question_id) ON DELETE CASCADE,
    unit_name        TEXT NOT NULL REFERENCES units(unit_name) ON DELETE RESTRICT,
    unit_code        TEXT NOT NULL,     -- denormalized code from units.unit_code
    unit_subject     TEXT NOT NULL CHECK (unit_subject IN ('MIS', 'ITC', 'DS')),
    unit_rank        INTEGER NOT NULL DEFAULT 1, -- 1 = first listed unit
    PRIMARY KEY (question_id, unit_name)
);

-- 5. Full worked solutions table (populated by Stage 3: scripts/build_solution_db.py)
CREATE TABLE IF NOT EXISTS solutions (
    question_id         TEXT PRIMARY KEY REFERENCES questions(question_id) ON DELETE CASCADE,
    exam_id             TEXT NOT NULL REFERENCES exams(exam_id) ON DELETE CASCADE,
    final_answer_latex  TEXT NOT NULL DEFAULT '', -- concise final answer / key takeaway
    key_concepts_json   TEXT NOT NULL DEFAULT '[]', -- JSON list of core concepts/frameworks
    solution_latex      TEXT NOT NULL,            -- complete LaTeX worked solution
    common_pitfalls     TEXT NOT NULL DEFAULT '', -- optional traps / distractor analysis
    verification_status TEXT NOT NULL DEFAULT 'draft'
                        CHECK (verification_status IN ('draft', 'verified', 'flagged')),
    notes               TEXT NOT NULL DEFAULT '',
    updated_at          TEXT NOT NULL
);

-- 6. Full-Text Search index (FTS5) over question text & unit labels
CREATE VIRTUAL TABLE IF NOT EXISTS questions_fts USING fts5(
    question_id UNINDEXED,
    plain_text,
    unit_label_raw,
    tokenize = 'unicode61'
);

-- Helpful Indexes
CREATE INDEX IF NOT EXISTS idx_exams_filter ON exams(subject, year, school);
CREATE INDEX IF NOT EXISTS idx_exams_school_code ON exams(school_code);
CREATE INDEX IF NOT EXISTS idx_questions_exam ON questions(exam_id, seq_in_exam);
CREATE INDEX IF NOT EXISTS idx_questions_type ON questions(question_type);
CREATE INDEX IF NOT EXISTS idx_questions_unclear ON questions(has_unclear_fig);
CREATE INDEX IF NOT EXISTS idx_qu_unit ON question_units(unit_name);
CREATE INDEX IF NOT EXISTS idx_qu_code ON question_units(unit_code);
CREATE INDEX IF NOT EXISTS idx_solutions_exam ON solutions(exam_id);
CREATE INDEX IF NOT EXISTS idx_solutions_status ON solutions(verification_status);
```

---

## 2. Portable JSON Schema (`db/questions.json`)

```json
{
  "schema_version": "1.0",
  "generated_at": "2026-12-06T08:50:00Z",
  "total_exams": 30,
  "total_questions": 420,
  "exams": [
    {
      "exam_id": "NCKU_114_MIS",
      "school_code": "NCKU",
      "school": "成功大學",
      "year": 114,
      "subject": "MIS",
      "exam_group": "",
      "pdf_path": "pdf/成功大學/NCKU_114_MIS.pdf",
      "tex_path": "tex/成功大學/NCKU_114_MIS.tex",
      "reference_notes": "",
      "question_count": 10,
      "updated_at": "2026-12-06T08:50:00Z"
    }
  ],
  "questions": [
    {
      "question_id": "NCKU_114_MIS__07",
      "exam_id": "NCKU_114_MIS",
      "school_code": "NCKU",
      "school": "成功大學",
      "year": 114,
      "subject": "MIS",
      "exam_group": "",
      "seq_in_exam": 7,
      "question_type": "選擇題",
      "section_num": "II",
      "section_instructions": "",
      "question_num": "3",
      "original_qnum": "II-3",
      "problem_label": "成功大學-114-MIS-II-3",
      "units": ["資訊安全與系統控制", "知識管理與人工智慧應用"],
      "unit_codes": ["MIS-08", "MIS-11"],
      "has_tikz": false,
      "has_unclear_fig": false,
      "unclear_figures": [],
      "has_table": false,
      "has_code": false,
      "pdf_path": "pdf/成功大學/NCKU_114_MIS.pdf",
      "tex_path": "tex/成功大學/NCKU_114_MIS.tex",
      "source_line": 95,
      "unit_label_raw": "資訊安全與系統控制, 知識管理與人工智慧應用",
      "audit_status": "unverified",
      "audit_note": "",
      "latex_body": "What is the primary objective of a \\textbf{Prompt Injection}?..."
    }
  ]
}
```

---

## 3. Common SQL Queries

### A. Count Questions per Unit by Subject
```sql
SELECT u.subject, u.unit_code, u.unit_name, COUNT(qu.question_id) AS cnt
FROM units u
LEFT JOIN question_units qu ON u.unit_name = qu.unit_name
GROUP BY u.unit_name
ORDER BY u.sort_order;
```

### B. Filter Past Questions by Subject, School, Year, and Unit
```sql
SELECT e.year, e.school, e.subject, q.question_type, q.original_qnum,
       q.unit_label_raw, q.latex_body
FROM questions q
JOIN exams e ON q.exam_id = e.exam_id
JOIN question_units qu ON q.question_id = qu.question_id
WHERE e.subject = 'DS'
  AND e.school IN ('成功大學')
  AND e.year BETWEEN 112 AND 115
  AND qu.unit_name IN ('堆積排序與優先佇列', '基礎圖形演算法')
  AND q.has_unclear_fig = 0
GROUP BY q.question_id
ORDER BY e.year DESC, e.school, q.seq_in_exam;
```

### C. Find Pending Cross-Subject Unit Tags for Audit
```sql
SELECT q.question_id, e.subject AS exam_subject, qu.unit_subject, qu.unit_code, qu.unit_name, e.tex_path, q.source_line
FROM questions q
JOIN exams e ON q.exam_id = e.exam_id
JOIN question_units qu ON q.question_id = qu.question_id
WHERE qu.unit_subject != e.subject AND instr(q.audit_note, '跨科單元') > 0
ORDER BY q.question_id, qu.unit_rank;
```

### D. List All Unclear Figures (`\unclearfig`)
```sql
SELECT q.question_id, e.school, e.year, e.subject, q.original_qnum, e.tex_path, q.source_line, q.unclear_fig_json
FROM questions q
JOIN exams e ON q.exam_id = e.exam_id
WHERE q.has_unclear_fig = 1
ORDER BY e.school, e.year DESC, e.subject, q.seq_in_exam;
```

### E. Full-Text Search (English or Chinese keywords)
```sql
SELECT q.question_id, e.school, e.year, e.subject, q.unit_label_raw, substr(q.plain_text, 1, 90) AS snippet
FROM questions_fts f
JOIN questions q ON f.question_id = q.question_id
JOIN exams e ON q.exam_id = e.exam_id
WHERE questions_fts MATCH 'normalization OR 正規化';
```
