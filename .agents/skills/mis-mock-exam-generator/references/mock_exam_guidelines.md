# Mock Exam Blueprints & Past-Question Modification Guidelines

Reference guidelines for `mis-mock-exam-generator` covering all three subjects (`MIS`, `ITC`, `DS`), 6 systematic question-modification strategies, and JSON blueprint schema.

---

## 1. Six Systematic Modification Strategies (改編考古題六大手法)

Every generated mock question should record one or more of the following strategy tags in `_blueprint.json`:

| 策略代碼 | 中文名稱 | 適用題型與操作方式 |
| :--- | :--- | :--- |
| `param_perturbation` | **數值與參數改編** | 替換遞迴式參數（刻意切換 Master Theorem Case）、更換 IPv4/IPv6 前綴與子網遮罩、改寫記憶體分頁大小／頻寬數值／雜湊表大小與鍵值序列。 |
| `structure_mutation` | **結構與圖樹變形** | 重新設計樹（Heap/BST/AVL/B-Tree）或有向加權圖的拓撲結構與節點鍵值（並以 TikZ 重繪），或替換關聯式資料庫 Schema 的資料表與主外鍵結構。 |
| `dual_concept_swap` | **對偶概念／演算法互換** | 維持原題問法與難度，將核心標的換為同單元對偶概念：如 Min-Heap ↔ Max-Heap、Prim ↔ Kruskal、Bellman-Ford ↔ Dijkstra、Preorder ↔ Postorder、Subset Sum 歸約 ↔ Vertex Cover 歸約、ERP ↔ SCM/CRM、Parallel ↔ Phased 轉換策略。 |
| `polarity_and_distractor` | **極性反轉與選項重組** | 保留 MCQ 核心考點，反轉問法（`correct` ↔ `NOT true`），重寫情境題幹並設計貼近常見迷思的新干擾選項。 |
| `domain_transfer` | **產業情境與新興科技移轉** | 仿照原申論／設計題提問框架，將個案產業移轉至新領域（如電商 → 智慧醫療／金融科技／半導體供應鏈），或將技術案例更新至近期趨勢（如 RAG、Agentic AI、Zero-Trust、AI Governance）。 |
| `synthesis_extension` | **跨題綜合與子題延伸** | 結合 2 道考古題的考點組成題組（例如：給定一有向加權圖，同時考拓撲排序＋Dijkstra＋複雜度比較；或給定電商情境，先畫 3NF ERD 再撰寫進階 SQL 與分析資安風險）。 |

---

## 2. Subject-Specific Default Blueprints (100 Points / 100 Minutes)

### A. MIS（管理資訊系統）
- **綜合／成大混合風格（預設）**：
  - **Part A — 選擇題與名詞簡答（30 分）**：6–8 題英文選擇題（各 2–3 分）＋ 4 格名詞填充簡答（12 分），涵蓋 IT 基礎設施、資安、企業應用、AI／新興科技。
  - **Part B — 系統設計與實務簡答（30 分）**：2–3 題（例如：3NF ER Diagram 設計 15 分＋UML／測試／系統轉換策略簡答 15 分）。
  - **Part C — 深度申論與個案分析（40 分）**：2 大題（各 20 分，每題 2–3 子問），結合競爭策略／企業系統導入／AI 治理與數位轉型。
- **政大申論風格（選用）**：
  - **Essay Questions（100 分）**：4 大題英文簡答（申論）題（各 25 分），涵蓋企業系統（ERP/SCM/CRM）、系統建置與專案管理、資安／IoT／雲端風險、生成式 AI 與組織策略。

### B. ITC（計算機概論）
- **綜合／成大混合風格（預設）**：
  - **Part I — Multiple-Choice Questions（30–36 分）**：10–12 題選擇題（每題 3 分），橫跨資料儲存、CPU 架構、OS 分頁／排班、網路協定、OOP、基礎資料結構。
  - **Part II — Short-Answer, Code Tracing & Calculation（34–40 分）**：4 題（遞迴／OOP 程式碼追蹤、IPv4/IPv6 子網路切割與 TCP/UDP 協定分析、CPU/OS 記憶體效能分析、新興硬體或 AI 觀念比較）。
  - **Part III — Database/SQL & Algorithm/SE Application（30 分）**：2 題（關聯鍵值定義＋3 題 SQL 查詢 15 分；軟體工程 Git/測試或演算法設計 15 分）。
- **政大簡答實作風格（選用）**：
  - **Short-Answer & Problem Solving（100 分）**：6–8 大題（每題 10–15 分，多含子題），涵蓋資料庫正規化／倉儲綱要、OOP 原理、資安密碼學、機器學習模型、Git/軟體工程、網路封包與 IP、程式追蹤與線性時間演算法撰寫。

### C. DS（資料結構與演算法）
- **綜合／成大標準風格（預設）**：
  - **Part A — Multiple-Choice Questions（36–40 分）**：9–10 題選擇題（每題 4 分），涵蓋漸近符號與主定理、排序演算法與下界、雜湊表、優先佇列與 Heap、攤銷分析、NP-Complete 基礎概念、字串／Trie。
  - **Part B — Tree & Graph Operations (Grouped)（30–34 分）**：2–3 組題組（每組含 TikZ 圖／樹）：例如 Min/Max-Heap 操作與分析、BST/AVL/Red-Black 樹插入刪除與還原、DAG 拓撲排序／MST／最短路徑追蹤。
  - **Part C — Algorithm Design, Analysis & Proof（30 分）**：2 大題（各 15 分）：例如 1 題動態規劃／貪婪演算法設計與複雜度分析（或圖論演算法設計）＋ 1 題 NP-Completeness 歸約證明或遞迴／攤銷分析證明。

---

## 3. Blueprint JSON Schema (`mock_exams/<mock_id>_blueprint.json`)

```json
{
  "schema_version": "1.0",
  "mock_id": "DS_mock_01",
  "title": "資管所模擬考（資料結構與演算法 DS — 第 1 回）",
  "subject": "DS",
  "style": "成功大學風格",
  "total_points": 100,
  "duration_minutes": 100,
  "generated_at": "2026-12-06T09:00:00Z",
  "exam_tex": "mock_exams/DS_mock_01.tex",
  "solution_tex": "mock_exams/DS_mock_01_sol.tex",
  "questions": [
    {
      "mock_qnum": "A-1",
      "question_type": "選擇題",
      "points": 4,
      "units": ["分治法與遞迴式求解"],
      "source_question_ids": ["NCKU_114_DS__01"],
      "modification_strategy": ["param_perturbation"],
      "difficulty": "medium",
      "design_notes": "改編自 NCKU 114 DS Q1，將遞迴式調整為 T(n) = 4T(n/2) + n^2 log n 以測驗 Master Theorem 進階 Case 2。"
    }
  ]
}
```
