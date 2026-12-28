# AGENTS.md — 資管所考古題資料庫專案指引（MIS / ITC / DS）

本專案為跨平台（Antigravity / Codex / Claude Code）共用的台灣研究所資管所考古題轉錄、多單元分類、資料庫建置、篩選出題、完整詳解撰寫與模擬考命題工作區。所有 Agent（包含主 Agent 與 Subagents）執行任務前均須遵守本指引。

## Stage 1、2、2.5 共用規則

以下規定優先於各平台舊範例。單元名稱和順序以 `curriculum_units.md` 為準，資料庫欄位補充見 [README.md](README.md)。批次工作由主 Agent 統一執行 `--build`，各工作者只改分配到的原始片段。

- **題型依序判斷**。共用情境、圖表、宣告或 Schema 且有多個獨立作答項時，整組標 `題組`，包含整組是非加解釋、共用資料表的多道 SQL 題。單純共用大題標題不合併。單題只選答案或判斷正誤標 `選擇題`，須自行寫程式、追蹤程式或撰寫 SQL 標 `程式題`，其餘含須解釋的單一是非題標 `簡答（申論）題`。
- **大題與作答說明**。羅馬大題由 I 依序遞增，同卷完整題號不得重複。保留原題的數字或字母小題號。大題共用作答指示在首題前獨立一行寫 `\subsection*{原文}`，只沿用至該羅馬大題結束。跨大題必要說明須各自保留，個別指示寫進 `exercise`。
- **例外**。一般 1～3 個單元。綜合題組、綜合填充或配合題可用 4 個，所有 4 單元及跨科題都要複核。5 個以上為錯誤。確認合理後僅在 `\begin{examtag}` 緊鄰上一行寫 `% [Audit-OK]`。此標記只解除單元例外，不能代替整卷稽核。
- **不入庫題目**。統計題（機率分布、估計、假設檢定、迴歸報表判讀等，64 單元白名單未涵蓋）目前不收錄資料庫，但 `.tex` 仍須完整轉錄與稽核。在該題 `\begin{examtag}` 上方連續註解內寫一行 `% [DB-Exclude] 統計題`，若同時有 `% [Audit-OK]`，後者仍須緊鄰標籤。只增刪此標記不影響稽核戳記。AI／機器學習或商業分析情境中僅提及迴歸的題目照常入庫。
- **缺漏**。圖表無法辨識才用 `\unclearfig`。文字缺漏在 `exercise` 內以 `% TODO-TEXT: 位置與原因` 記錄，保留可讀原文。僅有註解的空題無法入庫。仍有未補文字不得蓋章。
- **單卷稽核**。每次修正後執行 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex`，直接檢查最新原序內容。逐圖比對、檢查複雜表格與程式碼，全部通過方可簽註。編輯已稽核內容時須移除舊戳記，重新完成稽核再簽註。只做專項檢查不得蓋整卷戳記。

## 核心 Skills（單一正本位置：`.agents/skills/`）
1. **Stage 1 — PDF 轉 LaTeX、TikZ 繪圖與多單元標註**：
   - 必讀：`.agents/skills/mis-exam-transcriber/SKILL.md`
   - 三科 64 單元白名單：`.agents/skills/mis-exam-transcriber/references/curriculum_units.md`
   - LaTeX 共用模板：`.agents/skills/mis-exam-transcriber/resources/`
2. **Stage 2 — 驗證、建立 SQLite/JSON 資料庫、多單元稽核、彙整無法辨識圖表與篩選出題**：
   - 必讀：`.agents/skills/mis-exam-db-builder/SKILL.md`
   - 資料庫 Schema：`.agents/skills/mis-exam-db-builder/references/db_schema.md`
3. **Stage 2.5 — `.tex` 轉錄結果六大維度品質稽核（原卷 PDF 逐頁對照、TikZ 視覺驗收、編譯檢查）**：
   - 必讀：`.agents/skills/mis-exam-tex-auditor/SKILL.md`
   - 稽核完成後於 `.tex` 檔頭加註 `% Audited: YYYY-MM-DD | <Agent/Model> | PDF+TikZ+Compile verified`（跨科或 4 單元合理例外於該題上方加 `% [Audit-OK]`），重跑 `build_exam_db.py --build` 後，只有無待處理事項的題目會成為 `verified`；可用 `python3 scripts/build_exam_db.py --list-unaudited` 查詢待稽核清單。
4. **Stage 3 — 撰寫完整詳解與詳解資料庫建置**：
   - 必讀：`.agents/skills/mis-exam-solution-writer/SKILL.md`
   - 詳解 Schema：`.agents/skills/mis-exam-solution-writer/references/solution_schema.md`
5. **Stage 4 — 依考科改編、模仿考古題產出模擬考**：
   - 必讀：`.agents/skills/mis-mock-exam-generator/SKILL.md`
   - 命題藍圖與改編規範：`.agents/skills/mis-mock-exam-generator/references/mock_exam_guidelines.md`

## 強制規範（跨所有 Agent 一律遵守）
1. **強制視覺讀圖（禁止純文字抽取掃描 PDF）**：
   - `pdf/` 下的各校試題多為無 OCR 文字層之掃描 PDF。
   - 若工具支援原生多模態讀 PDF（如 Antigravity `read_file`、Claude Code `Read`），直接逐頁視覺檢視。
   - 若工具不支援原生 PDF 視覺渲染（如部分 Codex CLI 環境），**必須**先執行：
     ```bash
     bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh "pdf/<學校>/<檔名>.pdf"
     ```
     逐頁檢視 `/tmp/mis_exam_pages/<檔名>/page_*.png` 後完成轉錄，並刪除暫存圖檔資料夾。
2. **固定 6 參數考題標記（支援一題多單元）**：
   - 每道題目（或共用題幹／圖表之題組）前必須加上：
     `\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}\end{examtag}`
   - `<考科>` 限定 **`MIS`**、**`ITC`**、**`DS`** 三種。
   - `<題型>` 限定 **4 種**：`選擇題`（不分單選／多選，含只判斷正誤的單題）、`簡答（申論）題`、`程式題`、`題組`。
   - `<大題-題號>` 統一採連續羅馬數字大題編號（`I, II, III, IV, ...`）加連字號與題號（如 `I-3`、`II-2`、`III-1`；無分大題試卷統一為 `I-1..I-N`）。
   - `<單元>` 必須逐字符合 `curriculum_units.md` 的 **64 個標準單元小標**（通常 1～3 個，4 個須依上述例外規則複核，以 `, ` 分隔並依考科與章節順序排列；禁止加單元編碼或自行改名）。
3. **圖表處理原則（優先 TikZ；無法清楚辨識者標註並彙整 Markdown）**：
   - 凡清晰可辨識的樹、圖、ERD、UML、流程圖、邏輯閘與架構圖，**優先以 `tikz` 繪製**（上方標註 `% [TikZ Redraw] Source: ...`）。
   - 遇掃描模糊、浮水印遮擋或過於複雜無法清楚辨識之圖表，**嚴禁猜測數值或標籤**，一律使用 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與圖表內容描述>}`（上方加 `% TODO-FIG: ...`），並由 `python3 scripts/build_exam_db.py --build`（或 `--sync-unclear-report`）自動彙整至 `reports/unclear_figures.md`。
4. **檔案路徑、純題目分離與單一資料來源（Single Source of Truth）**：
   - 原始試題位於 `pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf`（請勿修改或移動 `pdf/`）。
   - 轉錄結果存於 `tex/<學校>/<學校代碼>_<年度>_<考科>.tex`（純題目片段，不含 `\documentclass`、配分或解答），為題目與單元標籤的**單一資料來源**；任何單元標籤修正須寫回 `.tex` 再重跑建庫。
   - 完整詳解存於 `solutions/<學校>/<exam_id>_sol.json`（與 `tex/` 嚴格分離，不污染純題目檔）。
   - 模擬考卷存於 `mock_exams/<mock_id>.tex` / `.pdf` / `_blueprint.json` / `_sol.tex`；出題須以改編、模仿 `db/exams.sqlite` 考古題為主，且每題須自行驗算確認無誤。
   - 批次執行時預設跳過已存在且非空的 `.tex` / `_sol.json` 檔，方便跨 Agent 分區續跑而不互相覆蓋。
