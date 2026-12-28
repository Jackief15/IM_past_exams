---
name: mis-mock-exam-generator
description: >-
  Generates realistic MIS graduate school mock exams by subject (MIS, ITC, or DS)
  primarily by imitating and systematically modifying real past exam questions
  from db/exams.sqlite, producing compilable LaTeX/PDF mock exam papers,
  machine-readable blueprint metadata (tracking every source_question_id and
  modification strategy), and optional companion full worked solutions under
  mock_exams/. Use this skill whenever the user asks to generate a mock exam,
  practice exam, or modified past-exam test for MIS, ITC, or DS (出模擬考題 /
  改編考古題 / 依考科命題).
---

# MIS Graduate Mock Exam Generator (`mis-mock-exam-generator`)

Use this skill for **Stage 4** of the MIS graduate exam bank pipeline: creating authentic, exam-grade **mock exams** for **`MIS`**, **`ITC`**, or **`DS`** by **imitating and modifying real past exam questions** stored in `db/exams.sqlite` (or `db/questions.json`).

---

## Core Philosophy: Grounded Imitation & Systematic Modification

1. **Always Grounded in Real Past Exams**:
   - Never invent generic, off-syllabus questions from scratch when relevant past exam questions exist in `db/exams.sqlite`.
   - First query `db/exams.sqlite` for the target subject (`MIS`, `ITC`, or `DS`)—and optional target school style, year window, or focus units—to inspect real question formats, wording cadence, difficulty, and high-frequency units.
2. **Meaningful Modification (Zero Verbatim Copying)**:
   - Every mock question MUST be genuinely new (a student who memorized past exam answers cannot guess the answer blindly), while faithfully preserving the exam's academic rigor, style, and unit coverage.
   - Read [references/mock_exam_guidelines.md](./references/mock_exam_guidelines.md) for the **6 structured modification strategies** and subject-specific blueprints.
3. **Full Provenance & Self-Solving Guarantee**:
   - Record every mock question's origin (`source_question_id` and `modification_strategy`) in both a LaTeX comment (`% [Inspired by: <question_id>] (<strategy>)`) and `mock_exams/<mock_id>_blueprint.json`.
   - **CRITICAL**: Independently solve and double-check EVERY generated question (math, recurrences, tree/graph traces, IP subnetting, SQL, code output, MCQ uniqueness) before finalizing the exam paper so there are **0 ill-posed or unsolvable questions**!

---

## Step 1: Gather Requirements & Query `db/exams.sqlite`

Determine the exam specification (use sensible defaults from [references/mock_exam_guidelines.md](./references/mock_exam_guidelines.md) if unspecified):
- **Subject (`<考科>`)**: `MIS`, `ITC`, or `DS` (one exam paper = one subject)
- **Target Style**: e.g., `成功大學風格`（英文混合選擇＋實作繪圖＋簡答）、`政治大學風格`（深度英文申論／演算法與觀念手寫）、或 `綜合模擬卷`（跨校題型均衡）
- **Focus Units / Year Range**: optional specific units or recent years (e.g., `112–115`)
- **Total Score & Time**: default **100 分 / 100 分鐘**
- **Language**: default **英文為主（或依目標學校風格中英雙語）**，與真實資管所考題一致
- **Companion Solutions**: whether to also produce `mock_exams/<mock_id>_sol.tex` + `.pdf`

Query `db/exams.sqlite` (via `python3` one-liner or `sqlite3`) to:
1. Check unit frequency distribution for the target subject.
2. Sample 15–30 candidate seed questions (`question_id`, `year`, `school`, `question_type`, `unit_label_raw`, `latex_body`) covering diverse high-frequency units.

---

## Step 2: Design the Mock Exam Blueprint (100 Points Total)

Select a balanced set of seed questions and plan the full 100-point blueprint before drafting:
- Ensure **no duplicate core concept** is tested redundantly across questions.
- Ensure point allocations across all questions and sub-questions sum **strictly to 100 points**.
- Ensure at least **70–85%** of questions are direct structured modifications of past questions from `db/exams.sqlite`, and up to **15–30%** may synthesize 2 past questions or adapt a past question's frame to a current 2025–2026 technology trend (e.g., Agentic AI, RAG, Post-Quantum Cryptography, Zero-Trust Architecture) in the exact style of recent exams.

---

## Step 3: Draft & Self-Verify Each Mock Question

Apply the subject-specific modification rules from [references/mock_exam_guidelines.md](./references/mock_exam_guidelines.md):
- **DS**: Perturb recurrence parameters (test a different Master Theorem case!), construct fresh trees/graphs/heaps with TikZ, swap dual operations (e.g., Prim ↔ Kruskal, Min-Heap ↔ Max-Heap, BST delete ↔ AVL insert/delete, Subset Sum reduction ↔ Vertex Cover / Independent Set reduction), change probing method or hash function.
- **ITC**: Change IPv4/IPv6 CIDR prefixes, swap TCP/UDP or paging/TLB parameters, alter recursive/OOP code logic so output changes non-trivially, modify relational DB schema/tables and SQL aggregation/division queries, invert MCQ polarity or swap distractors.
- **MIS**: Preserve the question's analytical structure while transferring to a fresh industry scenario (FinTech, Smart Healthcare, EV Supply Chain, SaaS/AI Platform), swap enterprise system focus (ERP ↔ SCM ↔ CRM), require a fresh 3NF ER Diagram / UML behavioral diagram for a new domain, or update emerging-tech essay prompts.

**Verification Gate (Mandatory before writing final `.tex`)**:
- For every calculation/algorithm/code/tree/graph question, verify the exact answer step-by-step (using Python in sandbox to double-check recursion traces, tree structures, topological sorts, subnet math, and Big-O comparisons whenever applicable!).
- For every `選擇題`, verify **exactly one** unambiguous correct option (or clearly state "Choose all that are true" if designing a multi-select item).

---

## Step 4: Output Files & Compile PDF (`mock_exams/`)

Write the following files under `mock_exams/` (naming convention: `<考科>_mock_<序號或主題>`, e.g., `DS_mock_01`, `MIS_mock_NCKU_01`):

1. **`mock_exams/<mock_id>.tex`**:
   - Standalone compilable LaTeX file referencing `.agents/skills/mis-exam-transcriber/resources/` (`preamble.tex`, `exam_style.tex`, `noteblock_no_section.sty`).
   - Clean exam cover/header box showing: **模擬考標題、考科、建議作答時間（100 分鐘）、總分（100 分）、題型與配分總覽**。
   - **Student-ready layout (1 Question per Page)**: default to **1 question per page** (`\clearpage` after every question) to provide ample hand-written answer space; hide unit tags & source provenance from visible printout by default (keep `% [Inspired by: <source_question_id>] (<strategy>) | Units: <單元1, 單元2>` as LaTeX comments above each question!).
   - Redraw all new trees/graphs/ERDs cleanly in **TikZ**.
2. **`mock_exams/<mock_id>_blueprint.json`**:
   - Structured JSON recording exam metadata, point breakdown, and for every mock question: `mock_qnum`, `question_type`, `points`, `units`, `source_question_ids`, `modification_strategy`, `difficulty` (`easy`/`medium`/`hard`), and `design_notes`.
3. **Compile Exam PDF**:
   ```bash
   xelatex -interaction=nonstopmode -halt-on-error -output-directory=mock_exams mock_exams/<mock_id>.tex
   xelatex -interaction=nonstopmode -halt-on-error -output-directory=mock_exams mock_exams/<mock_id>.tex
   ```
   Clean up `.aux/.log/.out/.toc` and verify exit code `0`.
4. **Optional Companion Full Worked Solutions (`mock_exams/<mock_id>_sol.tex` & `.pdf`)**:
   - Follow `.agents/skills/mis-exam-solution-writer/SKILL.md` to generate a matching worked-solution booklet containing each question's units, provenance reference (`改編自 <source_question_id>`), final answer, full step-by-step solution (with TikZ/code/frameworks), and common pitfalls, then compile with `xelatex`!
