# Stage 3 Prompts：讓 Agent 撰寫完整詳解並建立詳解資料庫

以下提供 Stage 3（完整詳解撰寫與驗證）的三種可直接複製貼上的 Prompt 範本，皆對應 `.agents/skills/mis-exam-solution-writer/`。

> **前置提醒**：撰寫詳解前，目標考卷的 `tex/<學校>/<exam_id>.tex` 須先完成轉錄並執行過 `python3 scripts/build_exam_db.py --build`，確保每個 `question_id` 已固定。

---

## 使用方式一：單份或小批次考古題撰寫完整詳解

適合先針對 1～2 份指定考卷撰寫高品質詳解並檢查排版品質：

```text
請讀取並嚴格遵循 `.agents/skills/mis-exam-solution-writer/SKILL.md` 與 `.agents/skills/mis-exam-solution-writer/references/solution_schema.md`，為以下考古題撰寫完整詳解：

目標試卷：
- `NCKU_114_DS`（題目來源：`tex/成功大學/NCKU_114_DS.tex`）
- `NCKU_114_MIS`（題目來源：`tex/成功大學/NCKU_114_MIS.tex`）

執行要求：
1. **嚴格分離**：不可修改 `tex/` 原檔；將完整詳解寫入 `solutions/<學校>/<exam_id>_sol.json`（每題均須包含 `final_answer_latex`、`key_concepts`、`solution_latex`、`common_pitfalls`）。
2. **依考科達成出版級詳解標準**：
   - **DS**：完整推導遞迴式與主定理（含正則條件驗證）、逐步展示 Heap/BST/AVL/圖形操作並優先以 **TikZ** 繪出最終樹／圖、演算法題附 `lstlisting` 虛擬碼與時空複雜度分析、NPC 證明須完整包含「$\in$ NP ＋ 多項式歸約 ＋ 雙向等價」。
   - **ITC**：選擇題逐一解析每個選項對錯；計算題（二補數、IEEE 754、IPv4/IPv6 子網切割、頻寬換算）完整列出計算過程；程式碼與 SQL 須對照原題 Schema 驗證無誤。
   - **MIS**：簡答（申論）題採「破題定義 → 教科書理論架構條列（含實務案例）→ 風險／挑戰與治理建議 → 總結」；ER Diagram 以 **TikZ** 繪製並驗證 1NF → 2NF → 3NF。
3. **自我驗算**：凡涉及數學計算、程式碼追蹤、樹／圖操作或子網切割，請用 Python 驗算確認答案 100% 正確後，將該題 `verification_status` 標為 `verified`。
4. **建庫與編譯驗證**：完成後執行 `python3 scripts/build_solution_db.py --build`，並用 `scripts/export_exam.py --with-solutions --compile` 產出該份試卷的「試題＋完整詳解 PDF」，確認 0 LaTeX 錯誤後回報 PDF 路徑。
```

---

## 使用方式二：平行 Subagents 批次撰寫詳解 ＋ 獨立覆核（Writer + Reviewer）

適合一次為整批考卷撰寫完整詳解並做二階段把關：

### 2A. Antigravity（`invoke_subagent`）

```text
請讀取 `.agents/skills/mis-exam-solution-writer/SKILL.md` 與 `references/solution_schema.md`。

請使用 `invoke_subagent`（每批 3～5 個 subagents，每個負責 1 份試卷），為【指定範圍，例如：成功大學 112～115 學年度 DS 全部】撰寫完整詳解並輸出至 `solutions/<學校>/<exam_id>_sol.json`（跳過已存在且全部 verified 之試卷）。

每個 Writer subagent 須：
1. 先讀取 `mis-exam-solution-writer/SKILL.md`、`solution_schema.md` 及對應 `tex/<學校>/<exam_id>.tex`。
2. 逐題撰寫符合考科標準的完整 LaTeX 詳解（含 TikZ 樹／圖／ERD、完整推導與常見陷阱），並以 Python 驗算數值／程式／遞迴題。
3. 確認每個 `question_id`、`question_type`、`original_qnum` 與題庫完全一致。

（選用強化把關）針對 DS 證明題與計算題，請再派發 Reviewer subagent 獨立重算與覆核所有 `draft` 題目，確認無誤後更新為 `verified`。

全部完成後，請由主 agent 執行 `python3 scripts/build_solution_db.py --build`，驗證 0 錯誤並回報各卷覆蓋率與任何 `flagged` 題目。
```

### 2B. Claude Code（`Agent` 平行分工）

```text
請讀取 `CLAUDE.md`、`.claude/skills/mis-exam-solution-writer/SKILL.md` 與 `.claude/skills/mis-exam-solution-writer/references/solution_schema.md`。

請使用 `Agent` 工具平行派發 subagents（建議 Opus 處理 DS 證明與計算、Sonnet/Opus 處理 MIS 與 ITC；每批 3～4 個，每個負責 1 份試卷），為【指定範圍】撰寫完整詳解至 `solutions/<學校>/<exam_id>_sol.json`（跳過已完成檔案）。

全部完成後，請由主代理執行 `python3 scripts/build_solution_db.py --build`，並視需要以 `scripts/export_exam.py --with-solutions --compile` 抽測編譯 PDF 確認排版 0 錯誤。
```

---

## 使用方式三：為「模擬考卷」或「篩選專題卷」撰寫完整詳解

若已經透過 Stage 2（`output/`）或 Stage 4（`mock_exams/`）產出一份 `.tex` 試卷，想直接為整份試卷產出詳解冊：

```text
請讀取 `.agents/skills/mis-exam-solution-writer/SKILL.md`，為試卷 `mock_exams/DS_mock_01.tex`（或 `output/<檔名>.tex`）撰寫獨立可編譯的完整詳解冊 `mock_exams/DS_mock_01_sol.tex`（含每一題的參考答案、核心考點、完整推導／TikZ 圖解／程式碼、與常見陷阱），以 `xelatex` 編譯確認 0 錯誤並輸出 PDF。
```
