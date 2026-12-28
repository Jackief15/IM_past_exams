# Solution Database Schema (`solutions/<學校>/*_sol.json` & SQLite `solutions` table)

This document defines the exact JSON structure, SQLite table schema, and validation rules for `mis-exam-solution-writer` and `scripts/build_solution_db.py`.

---

## 1. SQLite Table DDL (Inside `db/exams.sqlite`)

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS solutions (
    question_id         TEXT PRIMARY KEY REFERENCES questions(question_id) ON DELETE CASCADE,
    exam_id             TEXT NOT NULL REFERENCES exams(exam_id) ON DELETE CASCADE,
    final_answer_latex  TEXT NOT NULL DEFAULT '',
    key_concepts_json   TEXT NOT NULL DEFAULT '[]',
    solution_latex      TEXT NOT NULL,
    common_pitfalls     TEXT NOT NULL DEFAULT '',
    verification_status TEXT NOT NULL DEFAULT 'draft'
                        CHECK (verification_status IN ('draft', 'verified', 'flagged')),
    notes               TEXT NOT NULL DEFAULT '',
    updated_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_solutions_exam ON solutions(exam_id);
CREATE INDEX IF NOT EXISTS idx_solutions_status ON solutions(verification_status);
```

---

## 2. Per-Exam JSON Schema (`solutions/<學校>/<exam_id>_sol.json`)

Each exam has one standalone UTF-8 JSON file mirroring `tex/<學校>/<exam_id>.tex`:

```json
{
  "schema_version": "1.0",
  "exam_id": "NCKU_114_DS",
  "school": "成功大學",
  "year": 114,
  "subject": "DS",
  "source_tex": "tex/成功大學/NCKU_114_DS.tex",
  "solutions": [
    {
      "question_id": "NCKU_114_DS__01",
      "seq_in_exam": 1,
      "question_type": "選擇題",
      "original_qnum": "I-1",
      "final_answer_latex": "(d) $O(n^{0.51})$",
      "key_concepts": ["Master Theorem (主定理)", "遞迴式時間複雜度"],
      "solution_latex": "利用主定理（Master Theorem）分析遞迴式 $T(n) = 3T(n/9) + n^{0.51}$：\n\\begin{enumerate}[1.]\n  \\item 參數為 $a = 3$、$b = 9$、$f(n) = n^{0.51}$。\n  \\item 計算臨界多項式：$n^{\\log_b a} = n^{\\log_9 3} = n^{1/2} = n^{0.5}$。\n  \\item 比較 $f(n)$ 與 $n^{\\log_b a}$：取 $\\varepsilon = 0.01 > 0$，得 $f(n) = n^{0.51} = \\Omega(n^{0.5 + 0.01})$。\n  \\item 驗證正則條件（Regularity Condition）：$a f(n/b) = 3(n/9)^{0.51} = \\dfrac{3}{9^{0.51}} n^{0.51} \\le c f(n)$，其中 $c = 3 / 9^{0.51} \\approx 0.978 < 1$ 成立。\n  \\item 依主定理 Case 3，得 $T(n) = \\Theta(n^{0.51})$，故 Big-O 複雜度為 $O(n^{0.51})$，選 \\textbf{(d)}。\n\\end{enumerate}",
      "common_pitfalls": "誤將 $\\log_9 3$ 算成 $2$ 或 $3$，或誤以為 $n^{0.51}$ 與 $n^{0.5}$ 同階而套用 Case 2。",
      "verification_status": "verified",
      "notes": ""
    }
  ]
}
```

### Field Validation Rules
- `exam_id`: MUST match an existing `exam_id` in `db/exams.sqlite` `exams` table.
- `question_id`: MUST match `<exam_id>__<seq_in_exam:02d>` and exist in `questions` table.
- `question_type` & `original_qnum`: MUST match `questions.question_type` and `questions.original_qnum` verbatim.
- `solution_latex`: MUST be non-empty, brace-balanced, environment-balanced, and free of `\documentclass` / `\begin{document}`.
- `key_concepts`: JSON array of concise strings (at least 1 item recommended).
- `verification_status`: MUST be one of `"draft"`, `"verified"`, `"flagged"`.

---

## 3. Useful SQL Queries

### A. Solution Coverage per Exam
```sql
SELECT e.exam_id, e.school, e.year, e.subject,
       COUNT(q.question_id) AS total_questions,
       COUNT(s.question_id) AS solved_questions,
       SUM(CASE WHEN s.verification_status = 'verified' THEN 1 ELSE 0 END) AS verified_questions
FROM exams e
JOIN questions q ON e.exam_id = q.exam_id
LEFT JOIN solutions s ON q.question_id = s.question_id
GROUP BY e.exam_id
ORDER BY e.subject, e.year DESC, e.school;
```

### B. Find Questions Missing Solutions
```sql
SELECT q.question_id, e.school, e.year, e.subject, q.question_type, q.original_qnum
FROM questions q
JOIN exams e ON q.exam_id = e.exam_id
LEFT JOIN solutions s ON q.question_id = s.question_id
WHERE s.question_id IS NULL
ORDER BY e.subject, e.year DESC, q.seq_in_exam;
```
