---
name: mis-exam-solution-writer
description: >-
  Writes complete, rigorous, publication-grade LaTeX worked solutions for MIS
  graduate school past exams (MIS, ITC, DS) and generated mock exams, saving
  structured per-exam JSON files under solutions/<學校>/<exam_id>_sol.json (never
  polluting pure-question tex/ files), verifying mathematical/code/conceptual
  correctness, importing into db/exams.sqlite via scripts/build_solution_db.py,
  and exporting compilable solution PDFs. Use this skill whenever the user asks
  to write full worked solutions, verify solutions, build the solution database,
  or compile an exam with solutions (撰寫完整詳解 / 解答資料庫 / 詳解 PDF).
---

# MIS Graduate Exam Full Solution Writer (`mis-exam-solution-writer`)

Use this skill for **Stage 3** of the MIS graduate exam bank pipeline: writing thorough, textbook-grounded, self-contained **LaTeX worked solutions** for every question in `MIS`, `ITC`, and `DS` past exams (and Stage 4 mock exams), storing them cleanly in `solutions/<學校>/<exam_id>_sol.json`, and importing them into `db/exams.sqlite`.

---

## Core Design Principles

1. **Strict Separation from Pure Questions**:
   - **NEVER** write answers or solutions inside `tex/<學校>/*.tex`.
   - Store per-exam solutions as UTF-8 JSON at **`solutions/<學校>/<exam_id>_sol.json`** (Single Source of Truth for solutions), mirroring `tex/<學校>/<exam_id>.tex`.
   - For Stage 4 mock exams, store companion solutions at `mock_exams/<mock_id>_sol.tex` (and optionally `mock_exams/<mock_id>_sol.json`).
2. **Covers ALL 4 Question Types & ALL 3 Subjects**:
   - `選擇題`（不分單選／多選）, `簡答（申論）題`, `程式題`, `題組` across `MIS`, `ITC`, and `DS`.
3. **Bilingual Academic Clarity**:
   - Write worked explanations primarily in clear **Traditional Chinese**, while **preserving exact English technical terms** in parentheses or inline (e.g., `開放定址法（Open Addressing / Closed Hashing）`, `長鞭效應（Bullwhip Effect）`, `主定理（Master Theorem）`).
   - If the original question asks for an English essay/SQL/code/definition, provide the crisp English answer/code first (or bilingual key points) followed by detailed Chinese conceptual analysis so candidates can both understand deeply and write exam-ready English answers!

---

## Step 1: Verify Prerequisites

Before writing solutions for an exam `<exam_id>` (e.g., `NCKU_114_DS`):
1. Confirm `tex/<學校>/<exam_id>.tex` exists and has been built into `db/exams.sqlite` (`python3 scripts/build_exam_db.py --build`) so every `question_id` (`<exam_id>__01`, `<exam_id>__02`, ...) is fixed.
2. Read the exact questions from `tex/<學校>/<exam_id>.tex` (or query `db/exams.sqlite` for `exam_id = '<exam_id>'`).
3. Read [references/solution_schema.md](./references/solution_schema.md) for the exact JSON and SQLite schema.

---

## Step 2: Subject-Specific Full Solution Standards

Every solution entry MUST contain:
- `final_answer_latex`: concise final answer (e.g., `"(c)"`, `"(a)(b)(e)"`, `"$O(n^{0.51})$"`, or a 1–2 line executive conclusion for essays)
- `key_concepts`: list of 2–5 core concepts / theorems / textbook frameworks
- `solution_latex`: complete LaTeX worked solution meeting the subject standards below
- `common_pitfalls`: 1–3 common exam traps or distractor analyses

### A. DS（資料結構與演算法）詳解標準
- **漸近分析／遞迴式**：明確寫出遞迴參數（$a, b, f(n)$）、$n^{\log_b a}$ 計算、主定理（Master Method）適用 Case 與正則條件（Regularity Condition）驗證，或完整遞迴樹／代換法推導。
- **資料結構操作（Heap / BST / AVL / Red-Black / B-Tree / Hash）**：逐步列出每次插入／刪除／旋轉或探測序列（probe sequence），關鍵狀態優先以 **TikZ** 繪出操作前後或最終樹狀圖，並說明時間複雜度。
- **圖論演算法（BFS / DFS / Topological Sort / MST / Shortest Path / Max-Flow）**：列出每一步的佇列／堆疊／距離陣列（或鬆弛表）變化、邊選取順序與最終結果。
- **NP-Completeness 證明**：嚴格包含三大要件：(1) 證明目標問題 $\in \text{NP}$（給出多項式時間驗證器與 Certificate）、(2) 建構已知 NPC 問題至目標問題的多項式時間歸約 $f$（含時間複雜度說明）、(3) 嚴格證明雙向等價（Yes-instance $\iff$ Yes-instance）。
- **演算法設計／程式碼題**：先給出核心思路與不變量，再以 `\begin{lstlisting}` 提供乾淨虛擬碼或 Python/C++ 實作，最後嚴格分析時間與空間複雜度。

### B. ITC（計算機概論）詳解標準
- **選擇題**：先明確給出正確選項（單選或多選皆清楚列出），接著**逐一分析每個選項**（為何正確、其餘選項錯在哪裡）。
- **數位表示／網路計算（二補數、IEEE 754、IPv4/IPv6 子網路切割、頻寬換算）**：完整列出二進位展開、位元遮罩（Bitmask）、前綴長度差與 $2^k$ 計算過程，絕不跳步驟。
- **程式碼追蹤／OOP（C++/Python/Java）**：繪出呼叫堆疊（Call Stack）或逐步執行表；說明虛擬函式表（vtable）、動態繫結（Dynamic Binding）、抽象類別等核心機制並附簡短範例程式碼。
- **資料庫與 SQL**：明確定義 Superkey / Candidate Key / Primary Key / Foreign Key 差異；SQL 查詢須嚴格對照題目給定的 Schema（表名與欄位名零拼錯），並說明 `JOIN`、`GROUP BY`、`HAVING` 或關聯除法（`NOT EXISTS` / `COUNT(DISTINCT ...)`）邏輯。
- **作業系統／架構／AI 觀念**：結合 Brookshear 教材原理（如分頁表與 Thrashing、CPU 機器週期、異質運算 CPU/GPU/NPU）條列式作答。

### C. MIS（管理資訊系統）詳解標準
- **簡答（申論）題／策略分析題**：採用「**破題定義 → 理論架構展開（條列 3–5 點，每點含小標＋機制說明＋實務案例）→ 潛在挑戰／風險與治理對策 → 總結**」結構。適時引用 Laudon 17e 核心架構（如組織-管理-科技三構面、Porter 五力、價值鏈、SDLC/Agile、系統轉換四策略、CIA 三要素與控制架構）。
- **系統設計題（ER Diagram / 正規化 / UML）**：
  - ER Diagram：以 **TikZ** 繪製標準 ERD（標明 Entity、PK、FK、Cardinality / Multiplicity），並附上各資料表之關聯綱要與 **1NF → 2NF → 3NF** 檢核說明（消除部分相依與遞移相依）。
  - UML：準確區分結構圖（Class/Component/Deployment）與行為圖（Use Case/Sequence/Activity/State Machine），說明用途與適用開發階段。
- **名詞簡答／填充／選擇題**：給出標準中英文專有名詞，並簡述相近名詞的區別（如 IaaS vs PaaS vs SaaS、ERP vs SCM vs CRM vs PLM、Data Poisoning vs Prompt Injection）。

---

## Step 3: Write Per-Exam Solution JSON (`solutions/<學校>/<exam_id>_sol.json`)

Create `solutions/<學校>/` if needed and write UTF-8 JSON (`ensure_ascii=False, indent=2`) matching [references/solution_schema.md](./references/solution_schema.md).

### JSON Escaping Checklist
- Remember LaTeX backslashes inside JSON strings MUST be doubled (`\\textbf{...}`, `\\dfrac{1}{2}`, `\\begin{lstlisting}`).
- Ensure all `{ }`, `$ ... $`, and `\begin{...}`/`\end{...}` inside `solution_latex` are balanced so `xelatex` compiles cleanly with 0 errors.
- Avoid `\documentclass` or `\begin{document}` inside `solution_latex`.

---

## Step 4: Two-Pass Verification (Strongly Recommended for DS & Calculation Questions)

For maximum accuracy (especially DS proofs, recurrences, tree operations, IP subnetting, and SQL):
1. **Pass 1 (Writer)**: Generate `solutions/<學校>/<exam_id>_sol.json` with `verification_status: "draft"`.
2. **Pass 2 (Reviewer Subagent or Independent Self-Check)**:
   - Re-derive every math calculation, trace every code snippet / tree operation independently (optionally running a quick Python sanity check for recursion/tree/graph/subnet calculations!), verify every SQL query against the given schema, and check that MCQ answers match the question's polarity (`NOT true` vs `true`).
   - Update confirmed entries to `verification_status: "verified"`; mark any ambiguous original exam question (e.g., typo in source PDF or `\unclearfig`) as `"flagged"` with an explanation in `notes`.

---

## Step 5: Validate, Import into `db/exams.sqlite`, and Compile Solution PDF

Run the solution builder script:

```bash
# Validate all solutions/<學校>/*_sol.json and import into db/exams.sqlite + db/solutions.json
python3 scripts/build_solution_db.py --build

# Export a full exam with worked solutions compiled to PDF
python3 scripts/export_exam.py \
  --schools 成功大學 --years 114 --subjects DS \
  --with-solutions --compile \
  -o output/NCKU_114_DS_完整詳解.tex
```
