---
name: mis-exam-transcriber
description: >-
  Transcribes Taiwanese MIS graduate school past exam PDFs (資管所考古題) from
  pdf/<學校>/ into structured, parser-friendly LaTeX (.tex) files under tex/<學校>/,
  tagging every question with standardized 6-argument metadata (year, school,
  subject in {MIS, ITC, DS}, question type, original question number, and
  multi-unit labels from curriculum_units.md), prioritizing TikZ redraws for
  diagrams and logging any unclear/illegible figures with \unclearfig into
  reports/unclear_figures.md. Use this skill whenever the user asks to
  transcribe, convert, or classify MIS/ITC/DS past exam PDFs into LaTeX
  (資管所考古題 PDF 轉 LaTeX / 單元標註 / TikZ 繪圖 / 模糊圖表清單).
---

# MIS Graduate Past Exam Transcriber (`mis-exam-transcriber`)

Follow this exact, deterministic workflow whenever transcribing any MIS graduate school past exam PDF under `pdf/<學校>/`. Every convention here is designed so parallel subagents and different AI models produce uniform, compilable, parser-ready `.tex` files that seamlessly feed into `mis-exam-db-builder`, `mis-exam-solution-writer`, and `mis-mock-exam-generator`.

---

## Step 1: Parse Input Metadata & Determine Output Path

1. **Input Path Convention**:
   ```text
   pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf
   ```
   Examples:
   - `pdf/成功大學/NCKU_114_MIS.pdf`
   - `pdf/成功大學/NCKU_114_ITC.pdf`
   - `pdf/成功大學/NCKU_114_DS.pdf`
   - `pdf/政治大學/NCCU_114_MIS.pdf`
   - `pdf/政治大學/NCCU_114_ITC.pdf`
   (Automatically extensible to future schools such as `NTU`, `NYCU`, `NCU`, `NSYSU`, `NTUST`, `NTHU`, etc.)

2. **Extract Metadata Deterministically** (matching filename regex `^([A-Z0-9]+)_(\d{3})_(MIS|ITC|DS)$`):
   - `<學校代碼>` (`school_code`): e.g., `NCKU`, `NCCU`
   - `<年度>` (`year`): 3-digit ROC academic year, e.g., `110`–`115`
   - `<考科>` (`subject`): MUST be one of **`MIS`**, **`ITC`**, **`DS`**
   - `<學校>` (`school`): exact parent folder name under `pdf/`, e.g., `成功大學`, `政治大學`

3. **Output Path Convention**:
   - Save the output `.tex` fragment at:
     ```text
     tex/<學校>/<學校代碼>_<年度>_<考科>.tex
     ```
     (Create `tex/<學校>/` if it does not exist.)
   - Examples:
     - `pdf/成功大學/NCKU_114_MIS.pdf` → `tex/成功大學/NCKU_114_MIS.tex`
     - `pdf/政治大學/NCCU_114_ITC.pdf` → `tex/政治大學/NCCU_114_ITC.tex`

4. **Human-Readable Section Title** (for `\section*` & TOC):
   - Format: `<年度>學年 <學校> 資管所 <考科全名>（<考科代碼>）`
   - Subject full names:
     - `MIS` → `管理資訊系統`
     - `ITC` → `計算機概論`
     - `DS` → `資料結構與演算法`
   - Example: `\section*{114學年 成功大學 資管所 管理資訊系統（MIS）}`

---

## Step 2: Visually Inspect All Pages & Clean Content

**CRITICAL (Visual Reading Mandatory — Most Exam PDFs Are Scanned Images with NO OCR Text Layer)**:
Never rely on text-only extraction (`pdftotext`, `pypdf`, etc.), because scanned pages yield empty text and mathematical formulas, code indentation, underlined primary keys, and diagrams will be completely lost.
- **Antigravity (`read_file`) / Claude Code (`Read`)**: Read every page of the PDF directly with native multimodal PDF vision.
- **Codex / CLI agents without native multimodal PDF rendering**: First render all pages to 200 DPI PNGs:
  ```bash
  bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh "pdf/<學校>/<檔名>.pdf"
  ```
  Visually inspect every PNG in `/tmp/mis_exam_pages/<檔名>/page_*.png`, then delete `/tmp/mis_exam_pages/<檔名>` when done.

### MUST REMOVE (Strict Filtering Rules)
1. **Cover Pages & Administrative Boilerplate**:
   - Omit cover page headers (`國立成功大學 114學年度碩士班招生考試試題`, `編號：171`, `節次：第 3 節`, `不可使用計算機`, `請於答案卷(卡)作答，於試題上作答，不予計分`, `試題請隨卷繳交`, `第 1 頁，共 4 頁`).
2. **Point Allocations & Scoring Rubrics**:
   - Remove per-question and section-level point weights such as `(6%)`, `(12%)`, `(20%)`, `(25%)`, `(5 pts)`, `(10 pts in total)`, `[40%, 4% each]`, `（占 20 分）`, `（每題 4 分）`.
3. **Any Attached Answers / Solutions**:
   - If a PDF includes reference answers or solutions at the end, strip them completely. Keep `tex/` strictly pure-question.

### MUST KEEP (100% Fidelity)
1. **Original Language (Bilingual Preservation)**:
   - Preserve English questions in exact original English and Chinese questions in exact Traditional Chinese (do NOT translate English exam questions into Chinese or vice versa).
2. **Every Question, Sub-Question, Option, Code Block, Schema, and Table**:
   - Keep all MCQ options (`(a)–(d)`, `A.–E.`, `(1)–(5)`), sub-questions (`a., b., c.`, `1.1, 1.2`, `甲、乙、丙`), examples (`Example 1`, `Example 2`), and hints.
   - Preserve exact code formatting inside `\begin{lstlisting}...\end{lstlisting}`.
   - Preserve relational database schemas clearly, marking underlined primary keys with `\pk{attr}` (e.g., `Room(\pk{roomNo}, \pk{hotelNo}, type, price)`).
   - Standardize fill-in-the-blank underscores (`________`, `【 】`) to `\blank`.
   - Preserve all data tables using `tabular` + `booktabs`.

---

## Step 3: Classify Question Type & Multi-Unit Labels (`curriculum_units.md`)

1. **Read [references/curriculum_units.md](./references/curriculum_units.md)** before tagging.
   - Follow `AGENTS.md`. Retain a section's essential instructions on one line as `\subsection*{original wording}` before the first tag. Keep per-item instructions in `exercise`.
   - A shared heading alone does not form a group. Multiple separately answered items using one scenario, schema, table, or declaration are `題組`, including a bundled true/false set requiring explanations. Otherwise prioritize selection-only tasks, then programming tasks, then open responses.
2. **Allowed Question Types (`<題型>`)** — MUST be one of these exact **4 strings**:
   - `選擇題` — Multiple-choice questions (do NOT distinguish single-choice vs. multiple-select; include simple True/False without a required explanation)
   - `簡答（申論）題` — Short-answer, essay, open-ended discussion, fill-in-the-blank, calculation, tree/graph/ER/UML drawing, complexity analysis, a single True/False with required explanation, or formal proof
   - `程式題` — Code tracing / output prediction, algorithm or program implementation (C/C++/Java/Python/pseudocode), SQL query writing, or debugging
   - `題組` — Grouped multi-part questions sharing a common stem, diagram, schema, or passage with distinct sub-question numbers (e.g., `B-1-1`～`B-1-3`, `B-2-1`～`B-2-4`, or multi-part sets mixing question styles)
3. **Unified Section & Question Number (`<大題-題號>`)**:
   - Standardize EVERY question number into `<羅馬大題>-<題號>` (`I`, `II`, `III`, `IV`, ...):
     - Flatten all distinct exam sections sequentially into Roman numerals: e.g., 第一大題第 3 題 → `I-3`; 第 B 大題第 2 題 → `II-2`; 第 I 大題第 4 題 → `I-4`; Part A-I / Part A-II / Part B → `I-1..`, `II-1..`, `III-1..`.
     - If an exam has no separate sections (e.g., straight Q1–Q4), assign section `I` → `I-1`..`I-4`.
   - **CRITICAL for 題組**: Keep the shared stem/figure/schema and ALL its sub-questions in **ONE** `\begin{examtag}` + `\begin{exercise}` block using that grouped item's unified `<大題>-<題號>` (e.g. `III-1` for B-1 or `I-1` for Q1.1–1.2) so the shared context is never separated in the database!
4. **Multi-Unit Classification (`<單元1, 單元2>`)**:
   - **One question may belong to multiple units**: assign **1–3** primary units (up to 4 for large multi-topic `題組` or combined fill-in or matching bundles, always review all 4-unit and cross-subject cases, reject 5 or more) that the question genuinely tests.
   - **MUST** use exact Traditional Chinese strings from the **64-unit whitelist** in [references/curriculum_units.md](./references/curriculum_units.md) (NO unit codes like `MIS-06` or `DS-14` inside `\begin{examtag}`).
   - Separate multiple units with `, ` (ASCII comma + single space), ordered by **subject (`MIS` → `ITC` → `DS`) then textbook chapter order**.
   - Prioritize units matching the exam's `<考科>`. Use cross-subject units only when a question deeply tests a specific unit absent from the exam's own textbook (follow the Disambiguation Guide in `curriculum_units.md`).

---

## Step 4: Format the Output `.tex` File

Each `tex/<學校>/*.tex` file is a **pure content fragment** (NO `\documentclass`, NO `\usepackage`, NO `\begin{document}` / `\end{document}`), directly `\input{}`-able and deterministically parseable.

Always place the **6-argument `\begin{examtag}`** immediately before every `\begin{exercise}`:

```latex
\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}
\end{examtag}
\begin{exercise}
    ...
\end{exercise}
```

### File Header Template

```latex
% =========================================================================
% File: <學校代碼>_<年度>_<考科>.tex
% Source: pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf
% =========================================================================
\section*{<年度>學年 <學校> 資管所 <考科全名>（<考科代碼>）}
\addcontentsline{toc}{section}{<年度>學年 <學校> 資管所 <考科全名>（<考科代碼>）}
```

### LaTeX Formatting Conventions (MIS / ITC / DS)
- **Code Blocks**: Use `\begin{lstlisting}[language=C++]` (or `Python`, `Java`, `SQL`, or plain `\begin{lstlisting}` for pseudocode). Inline identifiers/code: `\code{startEngine()}` or `\texttt{...}`.
- **Relational Schemas**: Use `\pk{attr}` for underlined primary keys, e.g., `Booking(\pk{hotelNo}, \pk{guestNo}, dateFrom, dateTo, roomNo)`.
- **Asymptotic & Math Notation**: Use `$O(n \log n)$` or `$\BigO{n \log n}$`, `$\Omega(\cdot)$`, `$\Theta(\cdot)$`, `$\lfloor \cdot \rfloor$`, `$\lceil \cdot \rceil$`, `\dfrac{a}{b}`.
- **Escaping Special Characters**: Outside math mode and `lstlisting`, ALWAYS escape `_` (`\_`), `%` (`\%`), `&` (`\&`), `#` (`\#`), `$` (`\$`).
- **Options & Sub-questions**: Match source style cleanly with `\begin{enumerate}[(a)]`, `[(A)]`, `[a.]`, `[(1)]`, or `\item[\textbf{B-1-1.}]`.

---

## Step 5: Diagrams — Priority TikZ Redraw & Unclear Figure Logging

1. **Priority 1 — TikZ Redraw (Default for All Legible Figures)**:
   Whenever a diagram in the exam is clearly readable—including **binary trees, heaps, BSTs, AVL/Red-Black/B-trees, directed/weighted graphs, ER diagrams, UML diagrams, flowcharts, finite automata, logic gates, network topologies, memory/array/linked-list layouts, Gantt/PERT charts**—redraw it cleanly with `tikz` inside `\begin{center} \begin{tikzpicture} ... \end{tikzpicture} \end{center}`.
   - Always place a standardized comment directly above the TikZ block:
     ```latex
     % [TikZ Redraw] Source: <PDF_Filename>, Page <P>, Q<N> (verify visual accuracy)
     ```
2. **Priority 2 — Unclear, Illegible, Watermark-Obscured, or Complex Figures (`\unclearfig`)**:
   If ANY figure, chart, screenshot, circuit, or scanned table cannot be clearly read (e.g., blurry scan, low resolution, university watermark obscuring labels/weights/arrows, cut-off edge, or dense complex illustration unsuitable for TikZ):
   - **DO NOT guess illegible numbers, edge weights, or labels!**
   - Insert the standardized `\unclearfig` placeholder AND comment directly in the `.tex` file:
     ```latex
     % TODO-FIG: <PDF_Filename>, Page <P>, Q<N> | <無法清楚辨識之原因與圖表內容描述>
     \unclearfig{<PDF_Filename> (Page <P>, Q<N>)}{<無法清楚辨識之原因與圖表內容描述（例：掃描模糊／校徽浮水印遮蔽邊權重，疑為 5 節點有向加權圖）>}
     ```
   - **Dedicated Markdown Tracking (`reports/unclear_figures.md`)**:
     - Record every `\unclearfig` entry in `reports/unclear_figures.md` (format below).
     - Note: Running `python3 scripts/build_exam_db.py --build` (or `--sync-unclear-report`) automatically scans ALL `tex/<學校>/*.tex` files for `\unclearfig{...}{...}` and deterministically rebuilds `reports/unclear_figures.md` so no manual omission can ever occur!

---

## Step 6: Complete Few-Shot Examples (Real MIS / ITC / DS Past Questions)

### Example 1: MIS — Multi-Unit Fill-in & Essay (from `NCKU_114_MIS.pdf`)

```latex
% --- 簡答（申論）題 I-4（填充型簡答，跨多單元範例） ---
\begin{examtag}{114}{成功大學}{MIS}{簡答（申論）題}{I-4}{資訊科技基礎設施與新興科技, 資訊安全與系統控制, 企業應用系統（ERP、SCM、CRM）}
\end{examtag}
\begin{exercise}
    Please fill in the blanks in the following sentences:
    \begin{enumerate}[(1)]
        \item When a company intends to integrate all its business operations into a single digital platform, it needs to implement a(an) \blank\ system.
        \item The online deceptive act of \blank\ usually involves setting up a phony Web site setting up to induce the web site visitors to offer their confidential information.
        \item A company develops an online exhibition system to allow its customers in foreign countries to view the samples of the company's products online and offer their feedback to the company to enhance the efficiency of the product development process. This system can be seen as a module of a(an) \blank\ system.
        \item The service of \blank\ is a type of cloud hosting service in which service providers offer their clients a hosted server, an operating system, and probably some other applications (e.g., a database management system) to allow the clients to install their own applications on the designated server.
    \end{enumerate}
\end{exercise}

% --- 選擇題 II-3（AI 資安跨雙單元範例） ---
\begin{examtag}{114}{成功大學}{MIS}{選擇題}{II-3}{資訊安全與系統控制, 知識管理與人工智慧應用}
\end{examtag}
\begin{exercise}
    What is the primary objective of a \textbf{Prompt Injection}?
    \begin{enumerate}[a)]
        \item To bypass authentication mechanisms and gain unauthorized access to a system.
        \item To inject malicious code into a running application, causing it to malfunction.
        \item To manipulate the inputs given to a language model, tricking it into revealing sensitive information or performing unintended actions.
        \item To overload a server with excessive requests, leading to a denial-of-service condition.
    \end{enumerate}
\end{exercise}
```

### Example 2: ITC — Code Listing & Relational Schema SQL (from `NCKU_114_ITC.pdf`)

```latex
% --- 程式題 II-1（程式碼追蹤，跨雙單元） ---
\begin{examtag}{114}{成功大學}{ITC}{程式題}{II-1}{演算法基礎, 程式語言與物件導向}
\end{examtag}
\begin{exercise}
    Consider the following recursive function.
    \begin{lstlisting}[language=C++]
int Calculate(int n)
{
    if (n <= 2)
        return 1;
    else
        return Calculate(n - 2) + n;
}
    \end{lstlisting}
    What is the value returned by the function call \code{Calculate(7)}?
\end{exercise}

% --- 題組 III-4（資料庫綱要與 SQL 撰寫） ---
\begin{examtag}{114}{成功大學}{ITC}{題組}{III-4}{資料庫系統}
\end{examtag}
\begin{exercise}
    Describe the definition of superkey, primary key, and foreign key in the database, respectively. If there is a reservation system for a class, please describe the following. Write a \underline{SQL} command for each of the following 3 questions.

    \medskip
    \noindent\fbox{\parbox{0.96\linewidth}{
        Hotel (\pk{hotelNo}, hotelName, city)\\
        Room (\pk{roomNo}, \pk{hotelNo}, type, price)\\
        Booking (\pk{hotelNo}, \pk{guestNo}, dateFrom, dateTo, roomNo)\\
        Guest (\pk{guestNo}, guestName, guestTel)
    }}
    \begin{enumerate}
        \item[甲、] Show the price of all rooms in Taipei by increasing 10 percent of the original price.
        \item[乙、] List the guest names who book more than five times in one hotel.
        \item[丙、] List the guest names who used to book all hotels.
    \end{enumerate}
\end{exercise}
```

### Example 3: DS — TikZ Directed Weighted Graph & Grouped Question (from `NCKU_114_DS.pdf`)

```latex
% --- 題組 III-2（TikZ 重繪有向加權圖） ---
\begin{examtag}{114}{成功大學}{DS}{題組}{III-2}{基礎圖形演算法}
\end{examtag}
\begin{exercise}
    Use the following graph for questions B-2-1 through B-2-3.

    % [TikZ Redraw] Source: NCKU_114_DS.pdf, Page 5, B-2 (verify visual accuracy)
    \begin{center}
    \begin{tikzpicture}[
        node/.style={circle, draw, thick, minimum size=8mm, font=\sffamily},
        edge/.style={-{Stealth[length=2.5mm]}, thick},
        scale=1.0
    ]
        \node[node] (A) at (0, 0) {A};
        \node[node] (B) at (0.5, 2.0) {B};
        \node[node] (C) at (2.4, 2.4) {C};
        \node[node] (D) at (2.1, -0.2) {D};
        \node[node] (E) at (4.4, 0.9) {E};

        \draw[edge] (A) -- node[left] {1} (B);
        \draw[edge] (A) -- node[above] {8} (D);
        \draw[edge] (B) -- node[above] {3} (C);
        \draw[edge] (D) -- node[left] {3} (C);
        \draw[edge] (E) -- node[above right] {5} (C);
        \draw[edge] (E) -- node[below] {8} (B);
    \end{tikzpicture}
    \end{center}

    \begin{enumerate}
        \item[\textbf{B-2-1.}] If possible, provide two (2) valid topological orderings of the nodes in the graph above. If only one valid topological ordering exists, list that single ordering. If no valid topological ordering is possible, explain why.
        \item[\textbf{B-2-2.}] What is the worst-case Big-O running time of performing a topological sort on a graph represented using an adjacency list? Express your answer in terms of $V$ (the number of nodes) and $E$ (the number of arcs). No explanation is required.
        \item[\textbf{B-2-3.}] This graph is (Choose all that are true):
        \begin{enumerate}[a)]
            \item Directed
            \item Weakly connected
            \item Undirected
            \item Complete
            \item Acyclic
            \item Strongly connected
        \end{enumerate}
    \end{enumerate}
\end{exercise}
```

Missing text is distinct from an illegible figure. Keep the legible text in `exercise` with `% TODO-TEXT: location and reason` until restored. A comment alone is an error. Do not stamp incomplete transcripts.

### Example 4: Unclear / Obscured Figure Annotation (`\unclearfig`)

```latex
% TODO-FIG: NCKU_112_ITC.pdf, Page 3, Q7 | 掃描解析度過低導致邏輯閘輸入腳位標記模糊，無法確認第二層為 NAND 或 NOR 閘
\unclearfig{NCKU_112_ITC.pdf (Page 3, Q7)}{掃描解析度過低導致邏輯閘輸入腳位標記模糊，無法確認第二層為 NAND 或 NOR 閘}
```

---

## Step 7: Self-Check Before Finishing Any `.tex` File

Verify ALL 7 items before reporting completion:
1. **Filename & Tag Match**: `tex/<學校>/<學校代碼>_<年度>_<考科>.tex` matches `\begin{examtag}` fields 1–3 (`<年度>`, `<學校>`, `<考科>`) verbatim.
2. **Complete Question Coverage**: Every question and sub-question in the PDF is present in original order, with original English/Chinese wording intact.
3. **Zero Leaked Rubrics / Answers**: No point labels (`(6%)`, `(10 pts)`, `占 XX 分`), cover-page instructions, or reference answers remain.
4. **Controlled Vocabularies**: `<考科>` in `{MIS, ITC, DS}`, `<題型>` in the 4 allowed types (`選擇題`, `簡答（申論）題`, `程式題`, `題組`), and every unit in argument 6 appears verbatim in the 64-unit whitelist in `curriculum_units.md` (ordered by subject then chapter).
5. **Diagrams & Unclear Figures**: All legible diagrams are redrawn in TikZ (`% [TikZ Redraw]`); any illegible/ambiguous chart uses `\unclearfig{...}{...}` (`% TODO-FIG: ...`) and is recorded in `reports/unclear_figures.md`.
6. **Balanced LaTeX**: All `{ }`, `\begin{...}`/`\end{...}`, `$ ... $`, and special characters (`_`, `%`, `&`, `#`) are properly balanced and escaped.
7. **Validation Check**: Run `python3 scripts/build_exam_db.py` to confirm **0 errors** (and optionally test-compile with `xelatex`).
