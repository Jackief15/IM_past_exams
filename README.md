# 資管所考古題資料庫與出題系統（MIS / ITC / DS）

本專案旨在將台灣各校資訊管理研究所歷屆考古題（**管理資訊系統 MIS**、**計算機概論 ITC**、**資料結構與演算法 DS**）系統化整理，透過四階段 AI Agent 工作流完成：
1. **PDF → 結構化 LaTeX**（含年度、學校、考科、題型、多單元標註、TikZ 繪圖與無法清楚辨識圖表彙整清單）
2. **多單元分類稽核、SQLite/JSON 考古題資料庫建置與條件篩選出題系統**
3. **Agent 撰寫出版級完整詳解與詳解資料庫建置**
4. **Agent 改編、模仿考古題之分科模擬考出題系統**

---

## 專案目錄結構

```text
資管所考古題/
├── README.md                                                                 # 本說明文件
├── AGENTS.md                                                                 # 跨平台 Agent 共用指引（Antigravity / Codex / Claude Code）
├── CLAUDE.md                                                                 # Claude Code 專案入口指引
├── Management Information Systems_Managing the Digital Firm 17 ed_TOC.pdf    # MIS 課本目錄（Laudon 17e，Ch 1–15）
├── Computer Science- An Overview (12th Global Edition)_TOC.pdf               # ITC 課本目錄（Brookshear 12e，Ch 0–12）
├── Introduction to Algorithms_TOC.pdf                                        # DS 課本目錄（CLRS 4e，Ch 1–35 + App A–D）
├── pdf/                                                                      # 原始各校各年考古題 PDF（依學校分資料夾）
│   ├── <學校>/                                                               # 標準命名試卷，依目錄動態盤點
│   └── 資管/                                                                 # 尚未標準化的多層原始資料，另行盤點
├── prompts/                                                                  # [已備妥] 各階段可直接複製貼上的 Prompt 範本
│   ├── 01_pdf_to_tex_prompts.md                                              # Stage 1：PDF 轉 .tex、TikZ、\unclearfig、多單元分類
│   ├── 02_db_and_labelling_prompts.md                                        # Stage 2：建庫、多單元稽核、彙整圖表報告、條件出題
│   ├── 03_solution_writing_prompts.md                                        # Stage 3：Agent 撰寫完整詳解、驗算與詳解庫建置
│   ├── 04_mock_exam_prompts.md                                               # Stage 4：Agent 改編／模仿考古題出模擬考（MIS/ITC/DS）
│   └── 05_tex_audit_prompts.md                                               # Stage 2.5：原卷 PDF vs .tex 六大維度品質稽核（跨平台接力）
├── .agents/skills/                                                           # [已備妥] Skills 單一正本（.claude/skills 符號連結至此）
│   ├── mis-exam-transcriber/                                                 # Stage 1 Skill（PDF → .tex）
│   │   ├── SKILL.md
│   │   ├── references/curriculum_units.md                                    # 三科 64 個標準單元總表（源自三本 TOC）與消歧義指南
│   │   ├── resources/                                                        # LaTeX 樣式（preamble, exam_style, noteblock, main_template）
│   │   └── scripts/pdf_to_pngs.sh                                            # Ghostscript 200 DPI 轉圖腳本（供 CLI 視覺讀圖）
│   ├── mis-exam-db-builder/                                                  # Stage 2 Skill（.tex → SQLite/JSON、圖表報告、篩選出題）
│   │   ├── SKILL.md
│   │   └── references/db_schema.md                                           # SQLite DDL（含 FTS5 與 solutions 表）與常用 SQL
│   ├── mis-exam-tex-auditor/                                                 # Stage 2.5 Skill（原卷 PDF 對照、TikZ 視覺驗收、編譯檢查）
│   │   └── SKILL.md
│   ├── mis-exam-solution-writer/                                             # Stage 3 Skill（完整詳解撰寫與驗證）
│   │   ├── SKILL.md
│   │   └── references/solution_schema.md                                     # 詳解 JSON / SQLite Schema
│   └── mis-mock-exam-generator/                                              # Stage 4 Skill（改編／模仿考古題出模擬考）
│       ├── SKILL.md
│       └── references/mock_exam_guidelines.md                                # 六大改編手法、三科命題藍圖與 _blueprint.json Schema
├── .claude/skills -> ../.agents/skills                                       # Claude Code 自動載入符號連結
├── tests/test_exam_pipeline.py                                                # 轉錄、稽核與出卷回歸測試
├── scripts/                                                                  # 本地自動化工具腳本（純 Python 標準庫）
│   ├── build_exam_db.py                                                      # 驗證 tex/，重建 db/ 與 reports/unclear_figures.md
│   ├── export_exam.py                                                        # 依年度、學校、考科、單元、題型篩選出題並編譯 PDF
│   └── build_solution_db.py                                                  # 驗證 solutions/ 並匯入 db/exams.sqlite 與 db/solutions.json
├── tex/                                                                      # [Stage 1 產出] 結構化純題目 .tex（鏡像 pdf/<學校>/）
├── db/                                                                       # [Stage 2/3 產出] exams.sqlite, questions.json, solutions.json, stats_report.md
├── reports/                                                                  # [Stage 2 產出] unclear_figures.md（無法清楚辨識圖表彙整）
├── output/                                                                   # [Stage 2/3 產出] 篩選組卷之 .tex / .pdf（可含完整詳解）
├── solutions/                                                                # [Stage 3 產出] 各卷完整詳解 JSON（solutions/<學校>/<exam_id>_sol.json）
└── mock_exams/                                                               # [Stage 4 產出] 各科模擬考 .tex / .pdf / _blueprint.json / _sol.tex
```

---

## 題庫網站（`docs/`）

純靜態網站，可篩選、抽題、組卷、列印與下載 `.tex`。直接用瀏覽器開啟 `docs/index.html` 即可，不需要伺服器。

題目更新並重跑 `build_exam_db.py --build` 後，執行以下指令更新網站資料（需要 `xelatex` 與 `dvisvgm`，只重轉有變動的圖）：

```bash
python3 scripts/build_site.py
```

`docs/data/` 與 `docs/figures/` 為自動產生，請勿手動修改。遇到不支援的 LaTeX 指令時，腳本會列出題號並停止輸出。

---

## 資料集現況與命名規範

### 1. 現有考古題盤點

以 [最新建庫統計](db/stats_report.md) 為準。加入試卷後執行 `python3 scripts/build_exam_db.py --build` 更新各校、年度、科別與轉錄進度。只計入 `pdf/<學校>/<學校代碼>_<三碼年度>_<MIS|ITC|DS>.pdf`，按完整相對路徑比對轉錄結果。`pdf/資管/` 下的多層資料及壓縮檔另計，避免重複統計。已有題目片段與完成整卷稽核分開計數。

### 2. 標準檔名規則（可自由擴充他校，如 `NTU`、`NYCU`、`NCU`、`NSYSU`）
```text
pdf/<學校>/<學校代碼>_<年度>_<考科>.pdf
tex/<學校>/<學校代碼>_<年度>_<考科>.tex
solutions/<學校>/<學校代碼>_<年度>_<考科>_sol.json
```
- `<年度>`：3 碼民國學年度（如 `110`～`115`）。
- `<考科>`：嚴格限定 **`MIS`**（管理資訊系統）、**`ITC`**（計算機概論）、**`DS`**（資料結構與演算法）。

### 3. 三科 64 個標準單元列表（源自三本課本 TOC）
完整對照表（含單元編碼、英文原章名、各節重點與跨科消歧義規則）位於 [`.agents/skills/mis-exam-transcriber/references/curriculum_units.md`](.agents/skills/mis-exam-transcriber/references/curriculum_units.md)：
- **MIS（15 單元，`MIS-01`～`MIS-15`）**：對應 Laudon & Laudon (17e) Ch 1–15
- **ITC（13 單元，`ITC-00`～`ITC-12`）**：對應 Brookshear & Brylow (12e) Ch 0–12
- **DS（36 單元，`DS-01`～`DS-35` + `DS-APP`）**：對應 CLRS (4e) Ch 1–35 + Appendix A–D

---

## 四階段建置與使用流程

### Stage 1：PDF → 結構化 LaTeX、TikZ 繪圖與多單元標註
- Skill：[`.agents/skills/mis-exam-transcriber/SKILL.md`](.agents/skills/mis-exam-transcriber/SKILL.md)
- Prompt：[`prompts/01_pdf_to_tex_prompts.md`](prompts/01_pdf_to_tex_prompts.md)
- 重點：視覺逐頁讀取掃描 PDF → 保留原文中英題幹、`lstlisting` 程式碼與 `\pk{}` 主鍵 → 6 參數 `\begin{examtag}`（支援一題多單元）→ 清晰圖表優先以 `tikz` 繪製 → 模糊／遮蔽圖表以 `\unclearfig` 標註並彙整至 `reports/unclear_figures.md`。

### Stage 2：多單元稽核、建立資料庫與條件篩選出題
- Skill：[`.agents/skills/mis-exam-db-builder/SKILL.md`](.agents/skills/mis-exam-db-builder/SKILL.md)
- Prompt：[`prompts/02_db_and_labelling_prompts.md`](prompts/02_db_and_labelling_prompts.md)
- 重點：執行 `python3 scripts/build_exam_db.py --build` 驗證並建置 `db/exams.sqlite`、`db/questions.json`、`db/stats_report.md` 與 `reports/unclear_figures.md`；可用平行 subagents 進行多單元標籤稽核（寫回 `.tex` 重建）；並以 `scripts/export_exam.py` 依年度、學校、考科、單元與題型快速出題編譯 PDF。

### Stage 2.5：`.tex` 轉錄結果六大維度品質稽核（跨平台 Agent 接力）
- Skill：[`.agents/skills/mis-exam-tex-auditor/SKILL.md`](.agents/skills/mis-exam-tex-auditor/SKILL.md)
- Prompt：[`prompts/05_tex_audit_prompts.md`](prompts/05_tex_audit_prompts.md)
- 以 `--list-unaudited` 查詢尚未通過整卷稽核的檔案。修正後，直接編譯當前來源片段。這個模式驗證同一份內容並保留原順序與大題說明，無須事先建庫。

```bash
python3 scripts/build_exam_db.py --list-unaudited
python3 scripts/export_exam.py --from-tex "tex/成功大學/NCKU_114_ITC.tex" \
  --compile -o /tmp/audit_NCKU_114_ITC.tex
```

- 按 [共用規則](AGENTS.md) 逐頁對照原卷，逐圖檢查所有 TikZ，確認表格和程式碼排版。每次修正後須再編譯。完成後清除暫存檔，在首段註解內填入唯一有效的 `% Audited: YYYY-MM-DD | Agent | PDF+TikZ+Compile verified`。日期須為有效日期，Agent 請填實際名稱。批次結束由主 Agent 重建一次。未解除的疑義仍標為 `flagged`。
- `% [Audit-OK]` 只放在該題標籤緊鄰上一行，只解除已確認的跨科或 4 單元例外。圖表與缺字分別追蹤，`% TODO-TEXT:` 不屬於 `\unclearfig`。未完成文字轉錄不可簽註整卷。

### Stage 3：Agent 撰寫出版級完整詳解
- Skill：[`.agents/skills/mis-exam-solution-writer/SKILL.md`](.agents/skills/mis-exam-solution-writer/SKILL.md)
- Prompt：[`prompts/03_solution_writing_prompts.md`](prompts/03_solution_writing_prompts.md)
- 重點：詳解存為獨立的 `solutions/<學校>/<exam_id>_sol.json`（不改動純題目 `.tex`），涵蓋參考答案、核心考點、完整 LaTeX 詳解（含 TikZ 圖解／SQL／程式碼／申論架構）與常見陷阱；透過 `python3 scripts/build_solution_db.py --build` 匯入 `db/exams.sqlite`，並可用 `scripts/export_exam.py --with-solutions --compile` 一鍵產出含詳解 PDF。

### Stage 4：Agent 改編、模仿考古題出模擬考
- Skill：[`.agents/skills/mis-mock-exam-generator/SKILL.md`](.agents/skills/mis-mock-exam-generator/SKILL.md)
- Prompt：[`prompts/04_mock_exam_prompts.md`](prompts/04_mock_exam_prompts.md)
- 重點：依指定考科（`MIS`、`ITC` 或 `DS`）查詢 `db/exams.sqlite` 中的真實考古題，運用六大改編手法產出 100 分模擬考卷（`mock_exams/<mock_id>.tex` + `.pdf` + `_blueprint.json`），所有題目皆具改編溯源紀錄與自我驗算把關，並可一站式串接 Stage 3 產出完整詳解冊。

---

## 出題系統 `scripts/export_exam.py` 常用指令

- `--hide-units` 隱藏單元標籤、封面單元篩選條件及自動標題中的單元名稱。自訂 `--title`、題幹、關鍵字與檔名保留原文。
- `--per-page-type 選擇題=2` 可與 `--group-by exam` 一起使用。保持原題順序，遇到不同的每頁題數設定時換頁。長題可跨頁。
- `--from-tex` 僅供單卷稽核，可搭配 `-o`、`--compile` 和 `--keep-aux`。一般篩選匯出仍從 SQLite 讀取，編輯題目後請先重建。

預設版面設計：
- **第 1 頁**：標題、考科／篩選條件、總覽（`--group-by type` 顯示題型總覽；`--group-by exam` 顯示試卷總覽）。
- **第 2 頁起**：**Table of Problems**（`--group-by type` 以題型為 section；`--group-by exam` 以「學校-年份-考科」為 section，例如 `成功大學-115年-資料結構`；各題小標 `<學校>-<年度>-<考科>-<大題>-<題號>` 為 subsection，最右方對齊頁碼並支援點擊跳轉；可用 `--no-toc` 略過）。
- **題目頁面**：全題型預設 **1 題 1 頁**（每題結束自動 `\clearpage`），頁首左上角為標題、右上角為題目小標、頁尾中央為頁碼，題目框上方出處維持不變。

```bash
# 1. 查看目前資料庫內所有學校、年度、考科、題型與各單元題數
python3 scripts/export_exam.py --list-filters

# 2. 先用 --dry-run 預覽符合條件的題數與題型分布（不輸出檔案）
python3 scripts/export_exam.py \
  --years 112-115 \
  --schools 成功大學,政治大學 \
  --subjects MIS \
  --dry-run

# 3. 依年度、學校、考科篩選出題並直接編譯成 PDF（預設 --group-by type 依題型分組）
python3 scripts/export_exam.py \
  --years 112-115 \
  --schools NCKU \
  --subjects DS \
  --no-unclear-fig \
  --compile \
  -o output/NCKU_112-115_DS_歷屆精選.tex

# 3b. 改用「學校+年份」分組輸出（目錄 section 為 成功大學-115年-資料結構 等，維持原卷順序）
python3 scripts/export_exam.py \
  --subjects DS \
  --group-by exam \
  --compile \
  -o output/DS_by_exam.tex

# 4. 依單元（支援中文單元名、單元編碼 DS-14 或英文關鍵字）隨機抽題製作測驗卷（隱藏單元避免破梗）
python3 scripts/export_exam.py \
  --subjects DS \
  --units DS-06,DS-12,DS-20 \
  --shuffle --seed 2026 --per-type-limit 5 \
  --hide-units --reset-numbering-per-type \
  --title "資管所 DS 專題測驗卷" \
  --compile \
  -o output/DS_樹與圖測驗卷.tex

# 5. 匯出「試題＋完整詳解」PDF（需先完成 Stage 3 詳解匯入）
python3 scripts/export_exam.py \
  --schools 成功大學 --years 114 --subjects DS \
  --with-solutions --compile \
  -o output/NCKU_114_DS_含詳解.tex
```

---

## 核心格式規範速查

### 題庫欄位與分類

[AGENTS.md](AGENTS.md) 定義題型判斷順序。一般使用 1～3 個單元，綜合題組、綜合填充與配合題可用 4 個並複核，超過 4 個會停止建庫。同卷不得重複完整題號。大題作答指示用單行 `\subsection*{原文}` 放在大題第一題前，跨大題時重新指定。純題型標題不構成共用題幹。

[題庫 Schema](.agents/skills/mis-exam-db-builder/references/db_schema.md) 的題目物件另包含以下欄位。SQLite `questions` 與 `db/questions.json` 的每題均保留這些欄位。匯出單題時會附帶所屬大題的作答說明。

```json
{
  "section_instructions": "Part B. I. Single Choice (Choose the best answer)",
  "unit_label_raw": "資料儲存與數位表示",
  "audit_status": "unverified",
  "audit_note": ""
}
```

`section_instructions` 是原大題標題的 LaTeX 內容，SQLite 型別為 `TEXT NOT NULL DEFAULT ''`。無標題時留空。`audit_status` 為 `verified`、`unverified` 或 `flagged`。`audit_note` 列出待複核原因。同題可能有多個原因。

### 每題 6 參數標註格式（`\begin{examtag}` + `\begin{exercise}`）

```latex
\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<大題-題號>}{<單元1, 單元2>}
\end{examtag}
\begin{exercise}
    ...
\end{exercise}
```

- **允許考科（3 種）**：`MIS`、`ITC`、`DS`
- **允許題型（4 種）**：`選擇題`（不分單選／多選）、`簡答（申論）題`、`程式題`、`題組`
- **大題－題號格式**：統一採連續羅馬數字大題（`I, II, III, IV, ...`）加連字號與題號（如 `I-3`、`II-2`、`III-1`；無分大題試卷為 `I-1..I-N`），資料庫同步衍生 `section_num`、`question_num` 與 `problem_label`（`<學校>-<年度>-<考科>-<大題>-<題號>`）。
- **多單元標註**：使用 `curriculum_units.md` 64 單元白名單，多單元以 `, ` 分隔，依考科（`MIS → ITC → DS`）與章節順序排列。
- **圖表與模糊標註**：清晰圖表優先使用 `tikz` 繪製（`% [TikZ Redraw]`）；無法清楚辨識者使用 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與描述>}`（`% TODO-FIG`）並由 `scripts/build_exam_db.py` 自動整理至 `reports/unclear_figures.md`。

---

## 環境與共用模板

本工作區的腳本相容於舊版共用模板。[共用規範與模板同步差異檔](reports/skills_sync.patch) 涵蓋 Stage 1、2、2.5 的說明、欄位與字體備援。使用新版腳本無須先套用差異檔。

### LaTeX 編譯環境需求

- **引擎**：`xelatex`（支援 `xeCJK`）
- **執行環境**：Python 3.10 以上，SQLite 須支援 FTS5。掃描 PDF 轉圖需要 Ghostscript（`gs`）。使用 `python3 -B -m unittest discover -s tests` 執行回歸測試。
- **匯出與稽核字體**：正文依序嘗試 `LiSongPro`、`Songti TC`、`Noto Serif CJK TC`、`FandolSong-Regular.otf`，楷體依序嘗試 `BiauKaiTC-Regular`、`Kaiti TC`、`FandolKai-Regular.otf`。腳本產生文件時會補足舊模板的字體選擇設定。
- **主要套件**：`tcolorbox`、`tikz`、`pgfplots`、`listings`、`amsmath`、`amssymb`、`booktabs`、`enumitem`、`fancyhdr`、`datetime2`、`needspace`
