# Stage 2 Prompts：建立考古題資料庫、多單元分類稽核與依條件篩選出題

以下提供 Stage 2 的三種常用 Prompt 範本，皆對應 `.agents/skills/mis-exam-db-builder/`。

---

## 使用方式一：驗證 `tex/`、建立 SQLite/JSON 資料庫並產出 `reports/unclear_figures.md`

當一批或全部 `.tex` 檔轉錄完成後，直接複製以下 Prompt：

```text
請讀取並遵循 `AGENTS.md`、`.agents/skills/mis-exam-db-builder/SKILL.md`、`.agents/skills/mis-exam-db-builder/references/db_schema.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`，為 `tex/` 底下的所有資管所考古題建立資料庫：

1. 執行 `python3 scripts/build_exam_db.py --build`，檢查所有 `tex/<學校>/*.tex`：
   - 檔名與 6 參數 `\begin{examtag}{年度}{學校}{考科}{題型}{大題-題號}{單元}` 完全一致，`<大題-題號>` 同卷不重複且大題從 I 開始，符合連續羅馬數字格式（`I-3`, `II-2`），且緊接成對的 `\begin{exercise}...\end{exercise}`。
   - `<考科>` 為 `MIS / ITC / DS`，`<題型>` 屬於 4 種標準題型（`選擇題`、`簡答（申論）題`、`程式題`、`題組`），所有單元皆逐字吻合 64 單元白名單且排序正確。跨科及 4 單元須複核，5 個以上視為錯誤。
   - 無殘留配分標記或答案文字。
   - 若發現任何 `error`，先列出檔案與行號並修復後重跑。
2. 確認成功建置：
   - `db/exams.sqlite`（含 `exams`、`questions`、`units`、`question_units`、`solutions` 與 `questions_fts`）
   - `db/questions.json`（完整 UTF-8 JSON 題庫）
   - `db/stats_report.md`（各校／各年／各考科進度、64 單元題數分布、跨科待複核與已確認例外、4 單元、文字缺漏與 TikZ 清單）
   - `reports/unclear_figures.md`（所有 `\unclearfig` 無法清楚辨識圖表的專屬 Markdown 彙整清單）
3. 最後以 SQL 抽驗總試卷數、總題數、各考科題數、多單元題目比例與無法辨識圖表數，向我回報建庫結果。
```

---

## 使用方式二：平行 Subagents 多單元分類與標籤品質稽核（Multi-Unit Audit）

適合對批量轉錄後的單元標籤進行二次複核，確保「一題多單元」沒有漏標或跨科誤標：

```text
請讀取 `AGENTS.md`、`.agents/skills/mis-exam-db-builder/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`，執行試題資料庫的「多單元分類品質稽核」：

1. 先查詢 `db/exams.sqlite`，撈出以下優先複核題目（或指定範圍，如【指定考科／學校／年度／全部未驗證題目】）：
   - 跨科單元標籤（`question_units.unit_subject != exams.subject`）
   - 綜合題／題組／簡答（申論）題卻只標了 1 個單元的題目（檢查是否應補標第二、第三核心單元）
   - 單題標超過 3 個單元的題目（檢查是否過度標註）
   - 易混淆邊界題（如 AI 資安、資料庫與商業智慧、ITC 演算法 vs DS 圖論、雜湊表 vs 密碼學雜湊）
2. 平行派發 subagents（Antigravity 用 `invoke_subagent`、Claude Code 用 `Agent`、Codex 用平行 workers，每批 15～25 題）：
   - 每個 subagent 先讀取 `curriculum_units.md`，逐題檢視考科與 `latex_body`，給出確認或修正後的標準單元清單（通常 1～3 個，綜合題組、填充及配合題可至 4 個並複核，依規範排序）與 1 行判斷理由。
3. 將所有修正項寫回對應的原始 `tex/<學校>/*.tex`（維持 `.tex` 為單一資料來源 Single Source of Truth），若已稽核的內容有改動，移除失效戳記與不再適用的例外，單元複核不等於整卷稽核。由主 Agent 重新執行 `python3 scripts/build_exam_db.py --build`，並向我回報修正摘要。
```

---

## 使用方式三：依年度、學校、考科（MIS / ITC / DS）與單元篩選出題並編譯 PDF

可直接使用本地 CLI `scripts/export_exam.py`（0 Token 秒出卷），或貼入以下 Prompt 請 Agent 操作：

```text
請讀取 `AGENTS.md`、`.agents/skills/mis-exam-db-builder/SKILL.md`，使用 `scripts/export_exam.py` 從 `db/exams.sqlite` 依以下條件篩選試題並產出可編譯的 LaTeX 與 PDF 試卷：

篩選條件（請依需求修改）：
- 年度：`112-115`
- 學校：`成功大學,政治大學`（留空代表全部學校；亦支援代碼 `NCKU,NCCU`）
- 考科：`DS`（可填 `MIS`、`ITC`、`DS` 或多科逗號分隔）
- 單元：（留空代表該考科全範圍；或指定單元名／編碼如 `堆積排序與優先佇列,基礎圖形演算法` 或 `DS-06,DS-20`）
- 題型：（留空代表全部；或指定 `選擇題,簡答（申論）題,程式題,題組`）
- 排除無法清楚辨識圖表（`--no-unclear-fig`）：是
- 分組方式（`--group-by`）：`type`（依題型分組，預設）或 `exam`（依「學校-年份-考科」分組，如 `成功大學-115年-資料結構`）
- 是否隱藏單元標籤（測驗模式 `--hide-units` 隱藏封面、題目與自動標題的單元，請另檢查自訂標題和關鍵字）：否
- 是否附上完整詳解（`--with-solutions`）：否

輸出要求：
1. 先用 `--dry-run` 確認篩選題數與題型分布。
2. 正式輸出至 `output/<自訂檔名>.tex` 並加上 `--compile` 以 `xelatex` 編譯成 PDF。
3. 回報收錄總題數、各校各年與各單元題數分布、以及最終 PDF 路徑。
```
