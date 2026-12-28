# 資管所考古題題庫與出題系統（MIS / ITC / DS）

本專案系統化整理台灣各校資訊管理研究所歷屆考古題，涵蓋三個主要考科：**管理資訊系統（MIS）**、**計算機概論（ITC）**、**資料結構與演算法（DS）**，提供純靜態線上題庫網站（`docs/`）、結構化 LaTeX 題庫（`tex/`）、SQLite／JSON 資料庫（`db/`）與條件篩選組卷編譯工具（`scripts/`）。

---

## 題庫網站（`docs/`）

純靜態網站，支援依學校、年度、考科、題型、單元與關鍵字篩選、隨機抽題、自訂試卷、列印／另存 PDF 與下載可編譯的 `.tex` 檔。直接用瀏覽器開啟 `docs/index.html` 即可離線使用，不需要後端伺服器。

題目更新並重跑 `build_exam_db.py --build` 後，執行以下指令更新網站資料（需要 `xelatex` 與 `dvisvgm`，僅重轉有變動的圖）：

```bash
python3 scripts/build_site.py
```

`docs/data/` 與 `docs/figures/` 為自動產生，請勿手動修改。遇到不支援的 LaTeX 指令時，腳本會列出題號並停止輸出。

---

## 專案目錄結構

```text
資管所考古題/
├── README.md                          # 本說明文件
├── docs/                              # 純靜態題庫網站（可直接部署於 GitHub Pages）
│   ├── index.html                     # 網站主頁
│   ├── app.js / style.css             # 前端互動邏輯與樣式
│   ├── data/                          # 自動產生的題庫與 LaTeX 資料（questions.js, tex.js）
│   ├── figures/                       # 由 TikZ 編譯而成的 SVG 附圖
│   └── vendor/katex/                  # 自託管 KaTeX 數學式渲染套件
├── tex/                               # 結構化純題目 .tex（Single Source of Truth，依學校分資料夾）
├── db/                                # 建庫產出（exams.sqlite, questions.json, stats_report.md）
├── resources/                         # 共用規格與 LaTeX 模板
│   ├── curriculum_units.md            # 三科 64 個標準單元對照表與白名單
│   ├── db_schema.md                   # SQLite DDL（含 FTS5 全文檢索）與 JSON Schema
│   └── latex/                         # 共用 LaTeX 樣式（preamble, exam_style, noteblock, main_template）
├── scripts/                           # 本地自動化工具腳本（純 Python 標準庫）
│   ├── build_exam_db.py               # 驗證 tex/，重建 db/
│   ├── export_exam.py                 # 依年度、學校、考科、單元、題型篩選出題並編譯 PDF
│   └── build_site.py                  # 由 db/questions.json 產生 docs/ 網站資料與 SVG 附圖
└── tests/                             # 建庫、出卷與網站轉換回歸測試
```

---

## 資料集現況與命名規範

### 1. 現有考古題盤點

以 [最新建庫統計](db/stats_report.md) 為準。更新 `tex/` 後執行 `python3 scripts/build_exam_db.py --build` 即可同步重建資料庫與統計報告。

### 2. 標準檔名規則

```text
tex/<學校>/<學校代碼>_<年度>_<考科>[_<組別代碼>].tex
```

- `<年度>`：3 碼民國學年度（如 `105`～`115`）。
- `<考科>`：嚴格限定 **`MIS`**（管理資訊系統）、**`ITC`**（計算機概論）、**`DS`**（資料結構與演算法）。
- `<組別代碼>`（可選）：同校同年同考科有分組命題時附加，如 `_IM`（資管組）、`_TECH`（科技組）；未分組則省略。`\begin{examtag}` 維持 6 參數不變。

### 3. 單元分類依據與三科 64 個標準單元

本題庫的單元架構依據資管研究所三科最主流之核心教科書章節目錄（TOC）訂定，共計 **64 個全域唯一標準單元**：
- **MIS（15 單元，`MIS-01`～`MIS-15`）**：依據 Kenneth C. Laudon & Jane P. Laudon, *Management Information Systems: Managing the Digital Firm* (17th Ed.) Ch 1–15
- **ITC（13 單元，`ITC-00`～`ITC-12`）**：依據 J. Glenn Brookshear & Dennis Brylow, *Computer Science: An Overview* (12th Global Ed.) Ch 0–12
- **DS（36 單元，`DS-01`～`DS-35` + `DS-APP`）**：依據 Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest & Clifford Stein (CLRS), *Introduction to Algorithms* (4th Ed.) Ch 1–35 與 Appendix A–D

標註原則與詳細對照表（含單元編碼、英文原章名、各節判定依據與跨科消歧義規則）位於 [`resources/curriculum_units.md`](resources/curriculum_units.md)：
- 每題依核心考點標註 **1～3 個單元**（大型綜合題組最多 4 個並經人工複核），優先對應原考科單元，僅在明確考查他科專屬主題時跨科標註。
- 統計學專屬題目（機率分布、估計、假設檢定、迴歸報表判讀等，不在上述 64 單元白名單內）保留於 `.tex` 原始檔，但以 `% [DB-Exclude]` 排除而不收錄進題庫網站與資料庫。

---

## 建庫與出題工具使用方式

### 1. 驗證與重建資料庫（`scripts/build_exam_db.py`）

```bash
# 僅驗證 tex/ 語法、題號與單元標籤
python3 scripts/build_exam_db.py

# 驗證並重建 db/exams.sqlite、db/questions.json、db/stats_report.md
python3 scripts/build_exam_db.py --build

# 查詢尚未加上有效 % Audited: 戳記的試卷
python3 scripts/build_exam_db.py --list-unaudited
```

### 2. 篩選出題與編譯 PDF（`scripts/export_exam.py`）

- `--hide-units` 隱藏單元標籤、封面單元篩選條件及自動標題中的單元名稱。自訂 `--title`、題幹、關鍵字與檔名保留原文。
- `--per-page-type 選擇題=2` 可與 `--group-by exam` 一起使用。保持原題順序，遇到不同的每頁題數設定時換頁。長題可跨頁。
- `--from-tex` 僅供單卷原序編譯檢查，可搭配 `-o`、`--compile` 和 `--keep-aux`。一般篩選匯出從 SQLite 讀取，編輯題目後請先重建。

預設版面設計：
- **第 1 頁**：標題、考科／篩選條件、總覽（`--group-by type` 顯示題型總覽；`--group-by exam` 顯示試卷總覽）。
- **第 2 頁起**：**Table of Problems**（`--group-by type` 以題型為 section；`--group-by exam` 以「學校-年份-考科」為 section，例如 `成功大學-115年-資料結構`；各題小標 `<學校>-<年度>-<考科>-<大題>-<題號>` 為 subsection，最右方對齊頁碼並支援點擊跳轉；可用 `--no-toc` 略過）。
- **題目頁面**：全題型預設 **1 題 1 頁**（每題結束自動 `\clearpage`），頁首左上角為標題、右上角為題目小標、頁尾中央為頁碼。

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

# 5. 直接驗證並原序編譯單份 .tex 試卷
python3 scripts/export_exam.py \
  --from-tex "tex/成功大學/NCKU_114_ITC.tex" \
  --compile \
  -o /tmp/audit_NCKU_114_ITC.tex
```

---

## 核心格式規範速查

### 題庫 Schema 與欄位

完整 SQLite DDL 與 JSON 結構見 [`resources/db_schema.md`](resources/db_schema.md)。每道題目除了基本欄位外，另保留以下資訊：

```json
{
  "section_instructions": "Part B. I. Single Choice (Choose the best answer)",
  "unit_label_raw": "資料儲存與數位表示",
  "audit_status": "verified",
  "audit_note": ""
}
```

- `section_instructions`：原卷所屬羅馬大題的作答說明（`\subsection*{...}`），無說明時留空。
- `audit_status`：分為 `verified`（已對照原卷核對且無待處理項）、`unverified` 或 `flagged`；`audit_note` 列出待複核原因。
- 每題一般使用 1～3 個單元（綜合題組、綜合填充與配合題最多 4 個且須複核，超過 4 個會停止建庫）；同卷不得重複完整題號。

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
- **多單元標註**：使用 [`resources/curriculum_units.md`](resources/curriculum_units.md) 的 64 單元白名單，多單元以 `, ` 分隔，依考科（`MIS → ITC → DS`）與章節順序排列。
- **圖表與模糊標註**：清晰圖表優先使用 `tikz` 繪製；無法清楚辨識者使用 `\unclearfig{<PDF (Page P, QN)>}{<辨識問題與描述>}` 標註。

---

## 執行環境與測試

- **Python**：Python 3.10 以上（純標準庫，SQLite 須支援 FTS5）。
- **LaTeX 編譯環境**：`xelatex`（支援 `xeCJK`），建置網站附圖另需 `dvisvgm`。
- **字體備援**：正文依序嘗試 `LiSongPro`、`Songti TC`、`Noto Serif CJK TC`、`FandolSong-Regular.otf`；楷體依序嘗試 `BiauKaiTC-Regular`、`Kaiti TC`、`FandolKai-Regular.otf`。
- **主要 LaTeX 套件**：`tcolorbox`、`tikz`、`pgfplots`、`listings`、`amsmath`、`amssymb`、`booktabs`、`enumitem`、`fancyhdr`、`datetime2`、`needspace`。
- **執行測試**：
  ```bash
  python3 -B -m unittest discover -s tests
  node tests/site_app_check.js
  ```
