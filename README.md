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
│   ├── 成功大學/                                                              # NCKU 110–115 MIS / ITC / DS（18 份）
│   └── 政治大學/                                                              # NCCU 110–115 MIS / ITC（12 份）
├── prompts/                                                                  # [已備妥] 各階段可直接複製貼上的 Prompt 範本
│   ├── 01_pdf_to_tex_prompts.md                                              # Stage 1：PDF 轉 .tex、TikZ、\unclearfig、多單元分類
│   ├── 02_db_and_labelling_prompts.md                                        # Stage 2：建庫、多單元稽核、彙整圖表報告、條件出題
│   ├── 03_solution_writing_prompts.md                                        # Stage 3：Agent 撰寫完整詳解、驗算與詳解庫建置
│   └── 04_mock_exam_prompts.md                                               # Stage 4：Agent 改編／模仿考古題出模擬考（MIS/ITC/DS）
├── .agents/skills/                                                           # [已備妥] Skills 單一正本（.claude/skills 符號連結至此）
│   ├── mis-exam-transcriber/                                                 # Stage 1 Skill（PDF → .tex）
│   │   ├── SKILL.md
│   │   ├── references/curriculum_units.md                                    # 三科 64 個標準單元總表（源自三本 TOC）與消歧義指南
│   │   ├── resources/                                                        # LaTeX 樣式（preamble, exam_style, noteblock, main_template）
│   │   └── scripts/pdf_to_pngs.sh                                            # Ghostscript 200 DPI 轉圖腳本（供 CLI 視覺讀圖）
│   ├── mis-exam-db-builder/                                                  # Stage 2 Skill（.tex → SQLite/JSON、圖表報告、篩選出題）
│   │   ├── SKILL.md
│   │   └── references/db_schema.md                                           # SQLite DDL（含 FTS5 與 solutions 表）與常用 SQL
│   ├── mis-exam-solution-writer/                                             # Stage 3 Skill（完整詳解撰寫與驗證）
│   │   ├── SKILL.md
│   │   └── references/solution_schema.md                                     # 詳解 JSON / SQLite Schema
│   └── mis-mock-exam-generator/                                              # Stage 4 Skill（改編／模仿考古題出模擬考）
│       ├── SKILL.md
│       └── references/mock_exam_guidelines.md                                # 六大改編手法、三科命題藍圖與 _blueprint.json Schema
├── .claude/skills -> ../.agents/skills                                       # Claude Code 自動載入符號連結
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

## 資料集現況與命名規範

### 1. 現有考古題盤點（`pdf/`，共 30 份）

| 學校 | 學校代碼 | 涵蓋年度 | 考科與份數 | 小計 |
| :--- | :---: | :---: | :--- | :---: |
| 成功大學 | `NCKU` | 110–115 | `MIS`（6）、`ITC`（6）、`DS`（6） | 18 |
| 政治大學 | `NCCU` | 110–115 | `MIS`（6）、`ITC`（6） | 12 |
| **合計** | — | **110–115** | **MIS 12 / ITC 12 / DS 6** | **30** |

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

```bash
# 1. 查看目前資料庫內所有學校、年度、考科、題型與各單元題數
python3 scripts/export_exam.py --list-filters

# 2. 先用 --dry-run 預覽符合條件的題數與題型分布（不輸出檔案）
python3 scripts/export_exam.py \
  --years 112-115 \
  --schools 成功大學,政治大學 \
  --subjects MIS \
  --dry-run

# 3. 依年度、學校、考科篩選出題並直接編譯成 PDF
python3 scripts/export_exam.py \
  --years 112-115 \
  --schools NCKU \
  --subjects DS \
  --no-unclear-fig \
  --compile \
  -o output/NCKU_112-115_DS_歷屆精選.tex

# 4. 依單元（支援中文單元名、單元編碼 DS-14 或英文關鍵字）隨機抽題製作測驗卷（隱藏單元避免破梗）
python3 scripts/export_exam.py \
  --subjects DS \
  --units DS-06,DS-12,DS-20 \
  --shuffle --seed 2026 --per-type-limit 5 \
  --hide-units --reset-numbering-per-type \
  --title "資管所 DS 樹與圖專題測驗卷" \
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

### 每題 6 參數標註格式（`\begin{examtag}` + `\begin{exercise}`）

```latex
\begin{examtag}{<年度>}{<學校>}{<考科>}{<題型>}{<原始題號>}{<單元1, 單元2>}
\end{examtag}
\begin{exercise}
    ...
\end{exercise}
```

- **允許考科（3 種）**：`MIS`、`ITC`、`DS`
- **允許題型（4 種）**：`選擇題`（不分單選／多選）、`簡答（申論）題`、`程式題`、`題組`
- **多單元標註**：使用 `curriculum_units.md` 64 單元白名單，多單元以 `, ` 分隔，依考科（`MIS → ITC → DS`）與章節順序排列。
- **圖表與模糊標註**：清晰圖表優先使用 `tikz` 繪製（`% [TikZ Redraw]`）；無法清楚辨識者使用 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與描述>}`（`% TODO-FIG`）並由 `scripts/build_exam_db.py` 自動整理至 `reports/unclear_figures.md`。

---

## LaTeX 編譯環境需求

- **引擎**：`xelatex`（支援 `xeCJK`）
- **中文字體（macOS 內建）**：`LiSongPro`（正文）、`BiauKaiTC-Regular`（楷體）
- **主要套件**：`tcolorbox`、`tikz`、`pgfplots`、`listings`、`amsmath`、`amssymb`、`booktabs`、`enumitem`、`fancyhdr`、`datetime2`、`needspace`
