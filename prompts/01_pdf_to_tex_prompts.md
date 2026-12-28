# Stage 1 Prompts：資管所考古題 PDF → LaTeX 轉錄、TikZ 繪圖與多單元標註

以下提供三種可直接複製貼上的 Prompt 範本，皆對應 `.agents/skills/mis-exam-transcriber/`。

> **重要提醒**：`pdf/` 底下的資管所考古題多為**掃描影像 PDF（無純文字 OCR 層）**，所有 Agent 必須以視覺逐頁讀圖（Antigravity `read_file` / Claude Code `Read` / Codex 先跑 `.agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh`），嚴禁純文字抽取。

---

## 使用方式一：單份或小批次試跑轉錄（建議先測 2～3 份涵蓋 MIS / ITC / DS）

直接貼入對話框並替換目標檔案：

```text
請先讀取 `AGENTS.md` 的共用規則，再讀取並嚴格遵循 `.agents/skills/mis-exam-transcriber/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md` 的規範，將以下資管所考古題 PDF 轉錄為結構化 LaTeX 檔案：

目標檔案：
- `pdf/成功大學/NCKU_114_MIS.pdf`
- `pdf/成功大學/NCKU_114_ITC.pdf`
- `pdf/成功大學/NCKU_114_DS.pdf`

執行檢查清單：
1. **輸出路徑**：存為對應的 `tex/<學校>/<學校代碼>_<年度>_<考科>.tex`（純題目片段，不含 `\documentclass` 與 `\begin{document}`）。
2. **6 參數標籤環境**：每道題目（或題組）的 `\begin{exercise}` 前必須加上：
   `\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}\end{examtag}`
   - `<考科>` 限定 `MIS` / `ITC` / `DS`。
   - `<題型>` 限定 4 種：`選擇題`（不分單選／多選）、`簡答（申論）題`、`程式題`、`題組`（共用題幹／圖表的子題群打包在單一 `題組` 區塊）。
   - `<大題-題號>` 統一以連續羅馬數字大題加題號表示（`I-3`, `II-2`, `III-1`；無分大題者為 `I-1..I-N`）。
   - `<單元>` 必須逐字符合 `curriculum_units.md` 的 64 個標準單元白名單；**一題可標註多個單元（通常 1～3 個，綜合題組、填充與配合題可至 4 個並須複核，最多 4 個，以 `, ` 分隔，依考科與章節順序排列）**。
   - 題型優先順序見 `AGENTS.md`。保留必要的單複選、是非與作答方式，大題共用說明在首題前以單行 `\subsection*{原文}` 記錄。文字缺漏以 `% TODO-TEXT: 位置與原因` 記在題內，不可誤用圖表標記。
3. **純題目過濾與語言忠實保留**：
   - 移除封面、頁首頁尾、配分標記（如 `(6%)`、`(10 pts)`、`[40%, 4% each]`、`占 XX 分`）與任何附帶解答。
   - 原文為英文就保留英文、中文就保留中文；程式碼用 `lstlisting`，關聯資料庫主鍵用 `\pk{...}`，填充空格統一用 `\blank`。
4. **圖片優先 TikZ、無法清楚辨識則標註並彙整 Markdown**：
   - 清晰可辨識的樹、圖、ERD、UML、流程圖、邏輯閘、記憶體示意圖一律優先以 `tikz` 重繪（上方加 `% [TikZ Redraw] Source: ...`）。
   - 若遇掃描模糊、浮水印遮蔽數值／箭頭或過於複雜而無法清楚辨識之圖表，**不可猜測**，請插入 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與圖表內容描述>}`（上方加 `% TODO-FIG: ...`）。
5. **驗證與同步報告**：完成後執行 `python3 scripts/build_exam_db.py --sync-unclear-report`，確認 0 筆格式／白名單錯誤，並自動更新 `reports/unclear_figures.md` 後向我回報總題數、單元分布與無法辨識圖表清單。
```

---

## 使用方式二：平行派發 Subagents 批次轉錄（依所使用之 AI Agent 挑選）

適合一次轉錄整所學校或全部符合標準路徑與檔名的考古題（皆自動跳過已存在且非空的 `.tex` 檔，方便分區接力跑）。

### 2A. Antigravity（`invoke_subagent` / `flash`）

```text
請使用 `invoke_subagent` 工具（Model 選用 `flash`，每批最多同時派發 4～6 個 subagents，每個 subagent 負責 2～3 份 PDF），將 `pdf/` 底下【指定範圍，例如：成功大學 110～115 學年度全部，或全部標準命名試卷】轉錄為 `tex/<學校>/<同名>.tex`（跳過已存在且非空的 `.tex` 檔）。

請要求每個 subagent 嚴格遵守：
1. 先讀取 `AGENTS.md`、`.agents/skills/mis-exam-transcriber/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`。
2. 以 `read_file` 逐頁視覺檢視掃描 PDF，依照 6 參數 `\begin{examtag}` 格式、4 種標準題型（`選擇題`、`簡答（申論）題`、`程式題`、`題組`）、統一羅馬大題-題號（`I-1`, `II-2`）、64 單元白名單（支援一題多單元）、去配分／去封面規則、以及「優先 TikZ 繪圖、無法清楚辨識用 `\unclearfig` 標註」規則產出 `tex/<學校>/<同名>.tex`。
3. 完成後回報每份檔案的總題數、單元分布、TikZ 繪圖清單與 `\unclearfig` 清單。

所有 subagents 完成後，請由主 agent 執行 `python3 scripts/build_exam_db.py --build`，確認所有 `.tex` 皆 0 錯誤（若有錯誤先修復），並向我回報進度與 `reports/unclear_figures.md` 彙整結果。
```

### 2B. Claude Code（Sonnet / Opus 平行 Subagents）

```text
請讀取 `CLAUDE.md`、`AGENTS.md`、`.claude/skills/mis-exam-transcriber/SKILL.md` 與 `.claude/skills/mis-exam-transcriber/references/curriculum_units.md`。

接著請使用 `Agent` 工具平行派發 subagents（建議 Sonnet，每批同時 4～6 個，每個負責 2～3 份 PDF），將 `pdf/` 底下【指定範圍，例如：政治大學 110～115 學年度全部】轉錄為 `tex/<學校>/<同名>.tex`（跳過已存在且非空的 `.tex` 檔）。

每個 subagent 須：
1. 先讀取 `mis-exam-transcriber/SKILL.md` 與 `curriculum_units.md`。
2. 使用 `Read` 工具逐頁視覺讀取掃描 PDF（禁止純文字抽取）。
3. 嚴格依照 6 參數 `\begin{examtag}` 格式、4 種標準題型（`選擇題`、`簡答（申論）題`、`程式題`、`題組`）、統一羅馬大題-題號（`I-1`, `II-2`）、64 單元白名單（支援一題多單元）、保留原文中英文與 `lstlisting`／`\pk{}`、圖片優先 TikZ（無法清楚辨識者標 `\unclearfig`）寫出 `.tex`。
4. 完成後回報每份檔案的總題數與 `\unclearfig` 清單。

全部完成後，請由主代理執行 `python3 scripts/build_exam_db.py --build`，確認 0 錯誤並同步更新 `reports/unclear_figures.md`。
```

### 2C. Codex（CLI — 強制先轉 200 DPI PNG 視覺讀圖）

```text
請先閱讀 `AGENTS.md`、`.agents/skills/mis-exam-transcriber/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`。

請將 `pdf/` 底下【指定範圍，例如：成功大學 110～115 學年度 DS 全部】轉錄為 `tex/<學校>/<同名>.tex`（跳過已存在且非空的 `.tex` 檔；若支援平行 workers，每批 4～6 個，每個負責 2～3 份）。

每個轉錄任務必須嚴格遵守：
1. **視覺讀圖（禁止純文字抽取）**：先執行
   `bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh "pdf/<學校>/<檔名>.pdf"`
   逐頁檢視 `/tmp/mis_exam_pages/<檔名>/page_*.png` 後完成轉錄，並立即刪除該暫存資料夾。
2. 依 6 參數 `\begin{examtag}`、4 種題型（`選擇題`、`簡答（申論）題`、`程式題`、`題組`）、統一羅馬大題-題號（`I-1`, `II-2`）、64 單元白名單（一題可多單元）、優先 TikZ 繪圖、無法清楚辨識圖表加註 `\unclearfig{...}{...}` 寫出 `.tex`。
3. 全部完成後執行 `python3 scripts/build_exam_db.py --build`，確認 0 錯誤並產出 `reports/unclear_figures.md`。
```

---

## 使用方式三：獨立完整版 Prompt（適用外部模型或無 Skill 環境）

````text
You are a precise LaTeX transcription and textbook-unit classification assistant for Taiwanese MIS graduate school past exams (資管所考古題: MIS, ITC, DS).
Visually inspect EVERY page of `pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf` (scanned image PDFs) and transcribe it into a clean, parser-ready LaTeX fragment saved at `tex/<學校>/<學校代碼>_<年度>_<考科>.tex`.

### 1. Output Structure (NO \documentclass or \begin{document})
Start the file with:
```latex
% =========================================================================
% File: <學校代碼>_<年度>_<考科>.tex
% Source: pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf
% =========================================================================
\section*{<年度>學年 <學校> 資管所 <考科全名>（<考科>）}
\addcontentsline{toc}{section}{<年度>學年 <學校> 資管所 <考科全名>（<考科>）}
```

Wrap EVERY question (or grouped multi-part question) in a 6-argument `examtag` + `exercise`:
```latex
\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}
\end{examtag}
\begin{exercise}
    ...
\end{exercise}
```
- `<考科>`: MUST be `MIS`, `ITC`, or `DS`.
- `<題型>`: MUST be one of 4 strings: `選擇題` (both single-choice and multiple-select, plus simple True/False), `簡答（申論）題` (short-answer, essay, fill-in, calculation, diagram/ERD/UML, proof), `程式題` (code tracing, coding/algorithm implementation, SQL), `題組` (grouped multi-part questions sharing a stem/figure/schema).
- `<大題-題號>` (arg 5): MUST follow unified Roman-section format `<ROMAN>-<QNUM>` (`I-1`, `II-2`, `III-4`; flatten multi-level sections sequentially into `I, II, III, IV...`; single-section exams use `I-1..I-N`). Group shared-stem / shared-figure sub-questions into ONE `題組` block.

### 2. Strict Content Filtering & Bilingual Fidelity
- REMOVE: cover pages, page headers/footers, administrative instructions, point weights (`(6%)`, `(10 pts)`, `[40%, 4% each]`, `占 20 分`), and any attached answers.
- KEEP: exact original English/Traditional Chinese wording, all options, sub-questions, tables (`tabular` + `booktabs`), code blocks (`\begin{lstlisting}...\end{lstlisting}`), relational primary keys (`\pk{attr}`), and fill-in blanks standardized as `\blank`.

- Group multiple separately answered items based on one shared scenario, schema, table or declaration as `題組`, including bundled true/false with explanations. A shared heading alone does not create a group. A single true/false item requiring explanation is `簡答（申論）題`. Preserve essential instructions as a single line `\subsection*{original text}` before each applicable Roman section. Flag missing text inside the question with `% TODO-TEXT: location and reason`, never as an unclear figure.

### 3. Diagrams: TikZ First, `\unclearfig` for Illegible/Obscured Charts
- Legible trees (Heap/BST/AVL/B-tree), graphs, ERDs, UML, flowcharts, circuits: redraw cleanly in `\begin{center}\begin{tikzpicture}...\end{tikzpicture}\end{center}` prefixed with `% [TikZ Redraw] Source: <PDF>, Page <P>, Q<N>`.
- Blurry, watermark-obscured, low-contrast, or overly complex charts (DO NOT guess illegible values): insert
  `% TODO-FIG: <PDF>, Page <P>, Q<N> | <辨識問題與圖表內容描述>`
  `\unclearfig{<PDF> (Page <P>, Q<N>)}{<辨識問題與圖表內容描述>}`

### 4. Multi-Unit Classification (STRICT 64-Unit Whitelist — Exact Chinese Strings Only)
Tag 1–3 primary units (up to 4 for multi-topic 題組, fill-in or matching bundles, with mandatory review for all 4-unit and cross-subject items), separated by `, `, ordered by subject (`MIS` -> `ITC` -> `DS`) then chapter order. Do NOT include unit codes inside `\begin{examtag}`:

- **MIS (15)**: `數位企業與資訊系統導論`, `全球電子化企業與協同合作`, `資訊系統、組織與競爭策略`, `資訊系統的倫理與社會議題`, `資訊科技基礎設施與新興科技`, `資料庫與商業智慧基礎`, `電信、網際網路與無線科技`, `資訊安全與系統控制`, `企業應用系統（ERP、SCM、CRM）`, `電子商務、數位市場與行動商務`, `知識管理與人工智慧應用`, `決策支援與商業分析`, `資訊系統建置與開發`, `資訊系統專案管理與商業評估`, `全球資訊系統管理`
- **ITC (13)**: `計算機科學導論`, `資料儲存與數位表示`, `資料處理與計算機架構`, `作業系統`, `電腦網路與網際網路`, `演算法基礎`, `程式語言與物件導向`, `軟體工程`, `資料抽象與資料結構`, `資料庫系統`, `電腦圖學`, `人工智慧`, `計算理論與密碼學`
- **DS (36)**: `演算法與計算角色`, `基本排序與演算法分析入門`, `漸近符號與時間複雜度`, `分治法與遞迴式求解`, `機率分析與隨機演算法`, `堆積排序與優先佇列`, `快速排序`, `線性時間排序與排序下界`, `中位數與順序統計量`, `基礎資料結構`, `雜湊表`, `二元搜尋樹`, `紅黑樹與平衡搜尋樹`, `動態規劃`, `貪婪演算法`, `攤銷分析`, `擴充資料結構`, `B 樹與多路搜尋樹`, `互斥集合`, `基礎圖形演算法`, `最小生成樹`, `單源最短路徑`, `全點對最短路徑`, `最大流量問題`, `二分圖匹配`, `平行演算法`, `線上演算法`, `矩陣運算演算法`, `線性規劃`, `多項式與快速傅立葉轉換`, `數論演算法`, `字串比對與字串結構`, `機器學習演算法`, `NP 完全性與計算複雜度`, `近似演算法`, `離散數學與基礎數學工具`
````
