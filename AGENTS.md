# AGENTS.md — 資管所考古題資料庫專案指引（MIS / ITC / DS）

本專案為跨平台（Antigravity / Codex / Claude Code）共用的台灣研究所資管所考古題轉錄、多單元分類、資料庫建置、篩選出題、完整詳解撰寫與模擬考命題工作區。所有 Agent（包含主 Agent 與 Subagents）執行任務前均須遵守本指引。

## 核心 Skills（單一正本位置：`.agents/skills/`）
1. **Stage 1 — PDF 轉 LaTeX、TikZ 繪圖與多單元標註**：
   - 必讀：`.agents/skills/mis-exam-transcriber/SKILL.md`
   - 三科 64 單元白名單：`.agents/skills/mis-exam-transcriber/references/curriculum_units.md`
   - LaTeX 共用模板：`.agents/skills/mis-exam-transcriber/resources/`
2. **Stage 2 — 驗證、建立 SQLite/JSON 資料庫、多單元稽核、彙整無法辨識圖表與篩選出題**：
   - 必讀：`.agents/skills/mis-exam-db-builder/SKILL.md`
   - 資料庫 Schema：`.agents/skills/mis-exam-db-builder/references/db_schema.md`
3. **Stage 3 — 撰寫完整詳解與詳解資料庫建置**：
   - 必讀：`.agents/skills/mis-exam-solution-writer/SKILL.md`
   - 詳解 Schema：`.agents/skills/mis-exam-solution-writer/references/solution_schema.md`
4. **Stage 4 — 依考科改編、模仿考古題產出模擬考**：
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
     `\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<原始題號>}{<單元1, 單元2>}\end{examtag}`
   - `<考科>` 限定 **`MIS`**、**`ITC`**、**`DS`** 三種。
   - `<題型>` 限定 **4 種**：`選擇題`（不分單選／多選，含是非題）、`簡答（申論）題`、`程式題`、`題組`。
   - `<單元>` 必須逐字符合 `curriculum_units.md` 的 **64 個標準單元小標**（一題可標註 1～3 個單元，以 `, ` 分隔並依考科與章節順序排列；禁止加單元編碼或自行改名）。
3. **圖表處理原則（優先 TikZ；無法清楚辨識者標註並彙整 Markdown）**：
   - 凡清晰可辨識的樹、圖、ERD、UML、流程圖、邏輯閘與架構圖，**優先以 `tikz` 繪製**（上方標註 `% [TikZ Redraw] Source: ...`）。
   - 遇掃描模糊、浮水印遮擋或過於複雜無法清楚辨識之圖表，**嚴禁猜測數值或標籤**，一律使用 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與圖表內容描述>}`（上方加 `% TODO-FIG: ...`），並由 `python3 scripts/build_exam_db.py --build`（或 `--sync-unclear-report`）自動彙整至 `reports/unclear_figures.md`。
4. **檔案路徑、純題目分離與單一資料來源（Single Source of Truth）**：
   - 原始試題位於 `pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf`（請勿修改或移動 `pdf/`）。
   - 轉錄結果存於 `tex/<學校>/<學校代碼>_<年度>_<考科>.tex`（純題目片段，不含 `\documentclass`、配分或解答），為題目與單元標籤的**單一資料來源**；任何單元標籤修正須寫回 `.tex` 再重跑建庫。
   - 完整詳解存於 `solutions/<學校>/<exam_id>_sol.json`（與 `tex/` 嚴格分離，不污染純題目檔）。
   - 模擬考卷存於 `mock_exams/<mock_id>.tex` / `.pdf` / `_blueprint.json` / `_sol.tex`；出題須以改編、模仿 `db/exams.sqlite` 考古題為主，且每題須自行驗算確認無誤。
   - 批次執行時預設跳過已存在且非空的 `.tex` / `_sol.json` 檔，方便跨 Agent 分區續跑而不互相覆蓋。
