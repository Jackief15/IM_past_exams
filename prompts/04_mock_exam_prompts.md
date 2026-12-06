# Stage 4 Prompts：讓 Agent 改編、模仿考古題出模擬考（MIS / ITC / DS）

以下提供 Stage 4（模擬考自動命題）的三種可直接複製貼上的 Prompt 範本，皆對應 `.agents/skills/mis-mock-exam-generator/`。

> **前置提醒**：出題前請先確保已透過 Stage 2 建置好 `db/exams.sqlite`（目標考科至少已有數份考古題入庫），Agent 才能直接從資料庫撈取真實考古題作為改編母題。

---

## 使用方式一：依指定考科出 100 分模擬考（改編與模仿考古題為主）

直接貼入對話框並修改考科與偏好的風格：

```text
請讀取並嚴格遵循 `.agents/skills/mis-mock-exam-generator/SKILL.md` 與 `.agents/skills/mis-mock-exam-generator/references/mock_exam_guidelines.md`，為我出一份資管所模擬考卷：

命題設定（請依需求調整）：
- **考科**：`DS`（請三選一：`MIS` / `ITC` / `DS`）
- **目標風格**：`綜合模擬卷`（亦可指定 `成功大學風格` 或 `政治大學風格`）
- **總分與作答時間**：100 分 / 100 分鐘
- **參考考古題範圍**：`db/exams.sqlite` 中該考科近 5 年（110～115 學年度）歷屆試題
- **重點強化單元**：（留空代表依歷屆高頻單元均衡配題；或指定如 `堆積排序與優先佇列, 紅黑樹與平衡搜尋樹, 動態規劃, 基礎圖形演算法, NP 完全性與計算複雜度`）
- **輸出檔名**：`mock_exams/DS_mock_01`

核心命題規則：
1. **以修改、模仿考古題為主**：先查詢 `db/exams.sqlite` 檢視真實考題的題型、難度與出題語境，至少 75% 以上的題目須明確改編自真實考古題（運用數值參數改編、圖樹／Schema 結構變形、對偶演算法互換、極性反轉、產業情境移轉或跨題綜合），**嚴禁照抄原題**。
2. **來源溯源與藍圖檔**：於 `.tex` 每題上方以註解 `% [Inspired by: <source_question_id>] (<strategy>) | Units: <單元>` 紀錄出處（學生卷列印時不顯示單元與出處避免破梗），並同步輸出 `mock_exams/DS_mock_01_blueprint.json`。
3. **圖表優先 TikZ 與自我驗算**：所有新設計的樹、圖、ERD、UML 一律以 TikZ 繪製；每一題的數學推導、程式輸出、樹／圖操作或選擇題答案都必須先自行完整解過並驗算（DS/ITC 計算題可用 Python 輔助驗證），確保 0 瑕疵、總分精準等於 100 分。
4. **編譯輸出**：以 `xelatex` 編譯 `mock_exams/DS_mock_01.tex` 確認 0 錯誤，產出 `mock_exams/DS_mock_01.pdf` 並向我回報命題藍圖摘要（各題配分、涵蓋單元與改編來源）。
```

---

## 使用方式二：一站式產出「模擬考題卷 PDF ＋ 完整詳解冊 PDF」

一次同時產出學生測驗用試卷與教師／自修用完整詳解冊（串接 Stage 4 + Stage 3）：

```text
請同時讀取 `.agents/skills/mis-mock-exam-generator/SKILL.md`、`mock_exam_guidelines.md` 與 `.agents/skills/mis-exam-solution-writer/SKILL.md`，依以下規格產出一套完整的【考科：`MIS` / `ITC` / `DS`】模擬考題與完整詳解：

規格設定：
- **考科**：`MIS`（可改為 `ITC` 或 `DS`）
- **目標風格**：`成功大學風格`（可改為 `政治大學風格` 或 `綜合模擬卷`）
- **命題來源**：查詢 `db/exams.sqlite` 改編、模仿近 5 年考古題（100 分，100 分鐘）
- **輸出檔案**：
  1. `mock_exams/<考科>_mock_01.tex` 與 `.pdf`（純試題卷，隱藏單元與改編來源）
  2. `mock_exams/<考科>_mock_01_blueprint.json`（完整命題藍圖與母題溯源）
  3. `mock_exams/<考科>_mock_01_sol.tex` 與 `.pdf`（依 `mis-exam-solution-writer` 標準撰寫之完整詳解，含參考答案、核心考點、改編來源對照、TikZ 圖解／SQL／程式碼／論述框架與常見陷阱）

請確保兩份 `.tex` 均以 `xelatex` 編譯通過（0 錯誤），完成後回報題目分布摘要與兩份 PDF 路徑。
```

---

## 使用方式三：針對特定弱點單元的「專題改編練習卷」（Mini-Mock）

適合考前針對 2～4 個不熟的單元，請 Agent 改編考古題出 50 分／50 分鐘精實小考：

```text
請讀取 `.agents/skills/mis-mock-exam-generator/SKILL.md`，從 `db/exams.sqlite` 撈出【考科：`ITC`】中屬於【單元：`作業系統`, `電腦網路與網際網路`, `資料庫系統`】的歷屆考古題作為母題，透過改編數值、切換協定／分頁情境與重寫 SQL Schema，出一份 **50 分（50 分鐘）專題強化模擬小考**（`mock_exams/ITC_mini_OS_Net_DB.tex` + `_sol.tex` + `_blueprint.json`），並以 `xelatex` 編譯成 PDF。
```
