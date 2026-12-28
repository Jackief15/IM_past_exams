# Stage 2.5 Prompts：`.tex` 轉錄結果稽核（原卷 PDF 比對、TikZ 驗收、標籤校對與編譯檢查）

本文件提供給 **Antigravity / Claude Code / Codex** 等各平台 Agent 使用，用於對已完成轉錄的 `tex/<學校>/*.tex` 進行六大維度品質稽核，並將確認無誤的檔案標記為 `% Audited:`。未解除的跨科、4 單元、圖表及文字缺漏仍標為 `flagged`。

對應 Skill：[`.agents/skills/mis-exam-tex-auditor/SKILL.md`](../.agents/skills/mis-exam-tex-auditor/SKILL.md)

---

## 使用方式一：單份或小批次精審（推薦先抽查 2～3 份）

適合針對關鍵試卷（例如含大量 TikZ 圖表或程式碼的 DS / ITC 考卷）做逐頁精審：

```text
請讀取並嚴格遵循 `AGENTS.md`、`.agents/skills/mis-exam-tex-auditor/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`，對以下已轉錄的 `.tex` 檔案執行完整六大維度稽核：

目標檔案：
- `tex/成功大學/NCKU_114_DS.tex`（原卷：`pdf/成功大學/NCKU_114_DS.pdf`）
- `tex/成功大學/NCKU_114_ITC.tex`（原卷：`pdf/成功大學/NCKU_114_ITC.pdf`）

稽核步驟：
1. **逐頁視覺比對原卷 PDF 與 `.tex`**（禁止純文字抽取 PDF）：核對是否漏題、漏子題／選項、數學公式上下標／符號（`<` vs `\le`、`O` vs `\Omega`）、程式碼運算子與縮排、資料庫主鍵底線 `\pk{}`、表格數值與殘留配分。
2. **大題-題號與題型核對**：確認每題 `\begin{examtag}` 第 4 欄屬於 4 種標準題型（`選擇題 / 簡答（申論）題 / 程式題 / 題組`）、第 5 欄符合連續羅馬大題格式（`I-1, II-2, ...`）且與原卷大題切分一致。
3. **多單元標籤複核**：依 `curriculum_units.md` 64 單元白名單檢查是否漏標次要單元、過度標註或跨科誤標（若確屬合理跨科或 4 單元例外，於該題 `\begin{examtag}` 上一行加 `% [Audit-OK]`）。
4. **先修正原始片段，再進行 TikZ 視覺驗收與 `\unclearfig` 覆核**：
   - 執行 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` 實測 `xelatex` 編譯（0 錯誤），並視覺檢視編譯出的 PDF 內所有 TikZ 圖形、複雜表格與程式碼，與原卷 PDF 並排核對樹／圖／UML／ERD 正確性與版面無爆框，檢查後刪除 `/tmp/audit_<exam_id>.*`。
   - 若原檔有 `\unclearfig`，重看原卷確認是否可補繪為 TikZ；同時確認原卷沒有漏畫的圖表。
5. **加註稽核戳記**：如再修改須重做步驟 4。無文字缺漏且六項均通過，才於檔頭 `% Source:` 下方加上 `% Audited: YYYY-MM-DD | <Model> | PDF+TikZ+Compile verified`。
6. **驗證與重建資料庫**：執行 `python3 scripts/build_exam_db.py --build`，確認 0 錯誤後，條列回報每份檔案修正了哪些問題。
```

---

## 使用方式二：平行 Subagents 分批全量稽核（依 AI Agent 平台挑選）

所有版本皆會先執行 `python3 scripts/build_exam_db.py --list-unaudited` 找出缺少有效 `% Audited:` 的檔案，自動跳過已稽核檔案，方便多平台接力完成全部已轉錄試卷。

### 2A. Antigravity（`invoke_subagent`）

```text
請先執行 `python3 scripts/build_exam_db.py --list-unaudited` 取得尚未稽核的 `.tex` 清單。

接著請使用 `invoke_subagent`（每批同時 3～5 個 subagents，每個負責 2～3 份試卷；建議對含圖表／程式題的 DS 與 ITC 選用較高推理能力模型），針對【指定範圍，例如：成功大學 DS 全部，或全部未稽核試卷】執行完整轉錄品質稽核。

請要求每個 subagent 嚴格遵守：
1. 先讀取 `AGENTS.md`、`.agents/skills/mis-exam-tex-auditor/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`。
2. 以 `read_file` 逐頁視覺檢視原卷 `pdf/<學校>/<exam_id>.pdf` 並比對 `tex/<學校>/<exam_id>.tex`，完整檢查六大維度（漏題／公式與程式碼精度／主鍵 `\pk{}`／羅馬大題-題號與 4 題型／64 單元多單元標籤／TikZ 與 `\unclearfig`）。
3. 修正 `.tex` 後，針對單卷以 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` 實測 `xelatex` 編譯並逐圖比對全部 TikZ 並檢查複雜表格、程式碼與版面（測完刪除 `/tmp/audit_<exam_id>.*`）。
4. 每次修改後均重做步驟 3，確認無誤後在 `.tex` 檔頭加上 `% Audited: YYYY-MM-DD | Antigravity | PDF+TikZ+Compile verified`（合理跨科或 4 單元例外於該題標籤緊鄰上一行加 `% [Audit-OK]`），並回報逐檔修正清單。

全部 subagents 完成後，請由主 agent 執行 `python3 scripts/build_exam_db.py --build`，彙整全部修正項、更新後的稽核進度與剩餘 `\unclearfig` 清單給我。
```

### 2B. Claude Code（Opus / Sonnet 平行 Subagents）

```text
請讀取 `CLAUDE.md`、`AGENTS.md`、`.claude/skills/mis-exam-tex-auditor/SKILL.md` 與 `.claude/skills/mis-exam-transcriber/references/curriculum_units.md`，並執行 `python3 scripts/build_exam_db.py --list-unaudited` 確認待稽核清單。

請使用 `Agent` 工具平行派發 subagents（建議 Opus 負責 DS / ITC，Sonnet 或 Opus 負責 MIS；每批同時 3～5 個，每個負責 2 份試卷），對【指定範圍，例如：政治大學全部未稽核試卷】進行轉錄品質稽核：

每個 subagent 須：
1. 讀取 `mis-exam-tex-auditor/SKILL.md` 與 `curriculum_units.md`。
2. 使用 `Read` 工具逐頁視覺讀取 `pdf/<學校>/<exam_id>.pdf` 並對照 `tex/<學校>/<exam_id>.tex`，執行完整六大維度檢查。
3. 直接修正 `.tex` 內的任何漏字、公式／程式碼／`\pk{}` 錯誤、大題題號、題型、單元標籤或 TikZ 錯誤（若 `\unclearfig` 可辨識則補繪成 TikZ）。
4. 執行 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` 驗證 `xelatex` 0 錯誤，並以 `Read` 逐圖比對全部 TikZ，檢查複雜表格與程式碼，完成後刪除 `/tmp/audit_<exam_id>.*`。
5. 修改後須重做步驟 4，確認無誤才於檔頭加上 `% Audited: YYYY-MM-DD | Claude | PDF+TikZ+Compile verified` 並回報修正明細。

全部完成後，請由主代理執行 `python3 scripts/build_exam_db.py --build` 並回報總稽核報告。
```

### 2C. Codex（CLI — 強制轉 200 DPI PNG 視覺比對）

```text
請先閱讀 `AGENTS.md`、`.agents/skills/mis-exam-tex-auditor/SKILL.md` 與 `.agents/skills/mis-exam-transcriber/references/curriculum_units.md`，並執行 `python3 scripts/build_exam_db.py --list-unaudited` 取得待稽核檔案。

請針對【指定範圍，例如：成功大學 110～112 學年度未稽核試卷】執行轉錄結果稽核（若支援平行 workers，每批 3～4 個，每個負責 2 份）：

每個稽核任務必須嚴格遵守：
1. **視覺讀圖比對原卷（禁止純文字抽取）**：執行
   `bash .agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh "pdf/<學校>/<exam_id>.pdf"`
   逐頁檢視 `/tmp/mis_exam_pages/<exam_id>/page_*.png` 並與 `tex/<學校>/<exam_id>.tex` 逐題核對六大維度。
2. 直接修正 `.tex` 所有錯誤，以 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` 實測 `xelatex` 編譯；若該卷含 TikZ、複雜表格或程式碼，亦用 `.agents/skills/mis-exam-transcriber/scripts/pdf_to_pngs.sh` 將 `/tmp/audit_<exam_id>.pdf` 轉圖逐一比對全部圖形、表格及程式碼。
3. 清理 `/tmp/mis_exam_pages/<exam_id>`、`/tmp/mis_exam_pages/audit_<exam_id>` 與 `/tmp/audit_<exam_id>.*` 暫存檔。
4. 如有修改，重做步驟 2、3 後才於 `.tex` 檔頭寫入 `% Audited: YYYY-MM-DD | Codex | PDF+TikZ+Compile verified`（合理跨科或 4 單元例外於該題標籤緊鄰上一行加 `% [Audit-OK]`）。
5. 整批完成後由主 Agent 統一執行 `python3 scripts/build_exam_db.py --build`，確認 0 錯誤並回報修正摘要與最新稽核進度。
```

---

## 使用方式三：專項稽核（僅針對 TikZ 圖形與 `\unclearfig` 清單）

若只想快速專攻圖表品質與嘗試還原 `reports/unclear_figures.md` 內的待核對圖表：

```text
請讀取 `AGENTS.md`、`.agents/skills/mis-exam-tex-auditor/SKILL.md`、`db/stats_report.md` 與 `reports/unclear_figures.md`：

1. 先逐一檢視 `reports/unclear_figures.md` 中每一筆 `\unclearfig` 對應的原始 PDF 頁面，判斷是否能以高精準度辨識並重繪為乾淨 TikZ；若能辨識則直接替換原 `.tex` 的 `\unclearfig` 為 TikZ，若確實無法辨識則保留並確認描述準確。
2. 從 `db/stats_report.md` 的「TikZ 繪製題目清單」挑出所有含 TikZ 的試卷，逐卷以 `python3 scripts/export_exam.py --from-tex "tex/<學校>/<exam_id>.tex" --compile -o /tmp/audit_<exam_id>.tex` 編譯為暫存 PDF 並視覺對照原卷 PDF 檢查節點數值、箭頭方向、邊權重與版面排版，修正後重新編譯驗收再清理暫存檔。內容有改動須移除舊戳記，專項檢查不得簽註整卷。
3. 重新執行 `python3 scripts/build_exam_db.py --build`，回報成功還原的 `\unclearfig` 筆數與修正的 TikZ 題目清單。
```
