# 資管所考古題 — 三科標準單元總表與分類指南（MIS / ITC / DS）

本表嚴格依據 workspace 根目錄三本核心教科書的目錄（TOC）整理而成：
1. **MIS（管理資訊系統）**：*Management Information Systems: Managing the Digital Firm* (17th Ed., Laudon & Laudon) — 共 **15** 個標準單元（`MIS-01`～`MIS-15`，對應 Ch 1–15）
2. **ITC（計算機概論）**：*Computer Science: An Overview* (12th Global Ed., Brookshear & Brylow) — 共 **13** 個標準單元（`ITC-00`～`ITC-12`，對應 Ch 0–12）
3. **DS（資料結構與演算法）**：*Introduction to Algorithms* (4th Ed., Cormen, Leiserson, Rivest, Stein / CLRS) — 共 **36** 個標準單元（`DS-01`～`DS-35` 對應 Ch 1–35，`DS-APP` 對應 Appendix A–D）

三科合計 **64 個全域唯一之標準單元小標**。

**嚴格規定**：
- 所有試題的單元標籤（`\begin{examtag}` 第 6 欄與資料庫 `units`）**必須完全使用下方「標準單元小標」中的精確中文字串**，禁止自行縮寫、改寫或加註單元編碼。
- **一題可對應多個單元**：若單一題目（或題組／跨領域題）考查多個核心概念，請以**半形逗號加一個空白 `, `** 分隔，並依**「考科（`MIS` → `ITC` → `DS`）→ 單元章節順序」**排列。
- 每題以 **1～3 個最核心考查單元**為原則（綜合題組、綜合填充或配合題可增至 4 個，一律複核，5 個以上為錯誤），優先選擇**與該卷考科相符**之單元；僅當題目明確深度考查他科專屬單元（例如 `ITC` 試卷專考 `動態規劃` 或 `NP 完全性與計算複雜度`）時，方可跨科標註（建庫時會列為 `review` 供覆核，而非報錯）。

---

## 一、MIS（管理資訊系統，共 15 個單元）

教材來源：`Management Information Systems_Managing the Digital Firm 17 ed_TOC.pdf`（Laudon & Laudon, 17e）

### Part 1：組織、管理與網路化企業（Organizations, Management, and the Networked Enterprise）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `MIS-01` | `數位企業與資訊系統導論` | Ch 1: Information Systems in Global Business Today | 1-1～1-4：全球化與數位企業（Digital Firm）、資訊系統六大策略商業目標、資訊系統三構面（組織、管理、科技）、互補性資產（Complementary Assets）、技術觀點／行為觀點／社會技術系統（Sociotechnical Systems）。 |
| `MIS-02` | `全球電子化企業與協同合作` | Ch 2: Global E-business and Collaboration | 2-1～2-5：企業流程（Business Processes）、不同管理層級系統（TPS、MIS、DSS、ESS）、企業連結系統概論、電子化企業／電子商務／電子化政府、協同合作與社群商務（Collaboration & Social Business）、資訊系統部門組織與角色（CIO、CISO、CKO、CDO）。 |
| `MIS-03` | `資訊系統、組織與競爭策略` | Ch 3: Information Systems, Organizations, and Strategy | 3-1～3-5：組織特徵（常規、文化、政治、結構）、資訊系統對組織的經濟（交易成本理論、代理理論）與行為影響、波特五力模型（Porter's Competitive Forces）、價值鏈模型（Value Chain）、綜效（Synergies）、核心能力、網路經濟學（Network Economics）、虛擬公司、策略性資訊系統與 IT-Business 對齊（含開源策略／商業動機分析）。 |
| `MIS-04` | `資訊系統的倫理與社會議題` | Ch 4: Ethical and Social Issues in Information Systems | 4-1～4-5：資訊時代五大道德構面、引發倫理議題的關鍵科技趨勢、責任／問責／法律責任（Responsibility, Accountability, Liability）、倫理分析步驟與原則、隱私權與個資保護（GDPR、Cookie、監控）、智慧財產權（著作權、專利、營業秘密）、軟體與 AI 責任歸屬、資料品質與生活品質（數位落差、健康風險）。 |

### Part 2：資訊科技基礎設施（Information Technology Infrastructure）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `MIS-05` | `資訊科技基礎設施與新興科技` | Ch 5: IT Infrastructure and Emerging Technologies | 5-1～5-6：IT 基礎設施演進與驅動力（摩爾定律、梅特卡夫定律）、七大基礎設施元件、行動數位平台、IT 消費化與 BYOD、量子運算（Quantum Computing）、虛擬化（Virtualization）、雲端運算（IaaS/PaaS/SaaS、公有雲／私有雲／混合雲）、邊緣運算（Edge Computing）、綠色運算、Linux 與開源軟體、Web 服務／SOA／API、軟體委外與雲端服務、TCO 與 IT 治理。 |
| `MIS-06` | `資料庫與商業智慧基礎` | Ch 6: Foundations of Business Intelligence: Databases and Information Management | 6-1～6-5：傳統檔案環境問題（資料冗餘、不一致、程式資料相依）、DBMS 與關聯式資料庫（RDBMS）、主鍵／外鍵、實體關聯圖（ERD）與正規化（1NF/2NF/3NF）、非關聯式資料庫（NoSQL）、雲端資料庫與區塊鏈資料帳本、大數據（Big Data）、商業智慧基礎設施（資料倉儲、資料市集、Hadoop、記憶體內運算）、OLAP、資料探勘（Data/Text/Web Mining）、資料治理（Data Governance）與資料品質確保。 |
| `MIS-07` | `電信、網際網路與無線科技` | Ch 7: Telecommunications, the Internet, and Wireless Technology | 7-1～7-5：電腦網路組成與趨勢、主從架構（Client/Server）、封包交換、TCP/IP 協定、數位與類比訊號、網路類型（LAN/MAN/WAN）、傳輸媒體與頻寬、網際網路架構（IPv4/IPv6、DNS）、全球資訊網（Web 2.0/3.0、搜尋引擎）、行動通訊（4G/5G）、Wi-Fi／藍牙、RFID、無線感測網路（WSN）與物聯網（IoT）架構。 |
| `MIS-08` | `資訊安全與系統控制` | Ch 8: Securing Information Systems | 8-1～8-5：系統脆弱性、惡意軟體（病毒、蠕蟲、木馬、間諜軟體、勒索軟體）、駭客與網路犯罪（網路釣魚 Phishing、社交工程、DoS/DDoS、SQL 注入、身分竊盜，以及新興 AI 安全攻擊如 Data Poisoning、Prompt Injection）、內部威脅、法規遵循與數位鑑識、一般控制與應用控制、風險評估、資安政策、災難復原計畫（DRP）與營運持續計畫（BCP）、資訊系統稽核、身分驗證（IAM/MFA/生物辨識）、防火牆／IDS／IPS、加密與 PKI、區塊鏈交易安全、高可用性與數位韌性、雲端／行動／IoT 資安。 |

### Part 3：數位時代核心系統應用（Key System Applications for the Digital Age）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `MIS-09` | `企業應用系統（ERP、SCM、CRM）` | Ch 9: Achieving Operational Excellence and Customer Intimacy: Enterprise Applications | 9-1～9-5：企業系統與 ERP（整合跨部門營運與單一數位平台）、供應鏈管理（SCM、長鞭效應 Bullwhip Effect、推式與拉式模型、全球供應鏈、SCM 導入）、顧客關係管理（CRM、銷售自動化、營運型與分析型 CRM、顧客終身價值、客戶流失率）、產品生命週期管理（PLM）與跨企業應用整合挑戰、次世代雲端／行動／社群企業應用。 |
| `MIS-10` | `電子商務、數位市場與行動商務` | Ch 10: E-commerce: Digital Markets, Digital Goods | 10-1～10-7：電子商務八大獨特特徵、數位市場（資訊不對稱降低、搜尋成本、菜單成本、動態定價、去中介化）與數位商品特性、電子商務類型（B2C/B2B/C2C）與商業模式／營收模式、數位行銷（行為定向 Behavioral Targeting、長尾理論、社群電商）、B2B 交易與 EDI、行動商務（M-commerce、LBS、行動支付）、建置電商版圖（E-commerce Presence Map）。 |
| `MIS-11` | `知識管理與人工智慧應用` | Ch 11: Managing Knowledge and Artificial Intelligence | 11-1～11-5：資料／資訊／知識／智慧、內隱與外顯知識、知識管理價值鏈、企業級知識管理系統（ECM、專家定位、LMS）、知識工作系統（KWS、CAD、VR/AR）、AI 演進與分類（弱 AI、強 AI、AGI）、專家系統、機器學習、神經網路與深度學習（含 Transformer、Attention 機制、大型語言模型 LLM、生成式 AI）、基因演算法、NLP／電腦視覺／機器人、智慧代理人（Intelligent Agents）。 |
| `MIS-12` | `決策支援與商業分析` | Ch 12: Enhancing Decision Making | 12-1～12-5：決策類型（結構化、半結構化、非結構化）、Simon 決策四階段（情報、設計、選擇、實施）、Mintzberg 管理者角色、真實世界與高速自動化決策、商業智慧（BI）與商業分析（描述／預測／規範分析、地理資訊系統 GIS）、作業與中階管理決策支援（DSS、樞紐分析、敏感度分析）、高階主管支援系統（ESS）、平衡計分卡（Balanced Scorecard）、KPI 與企業績效管理（BPM/EPM）。 |

### Part 4：系統建置與管理（Building and Managing Systems）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `MIS-13` | `資訊系統建置與開發` | Ch 13: Building Information Systems | 13-1～13-6：系統開發與組織變革光譜（自動化、流程合理化、企業流程再造 BPR、典範轉移）、系統分析與設計、測試（單元／系統／驗收測試、Stub/Method Stub）、系統轉換與安裝策略（平行轉換 Parallel、直接切換 Direct Cutover、試行 Pilot、分階段 Phased）、結構化方法（DFD、結構圖）與物件導向開發（UML 結構圖／行為圖）、傳統 SDLC、雛型法（Prototyping）、套裝軟體／委外／終端使用者開發、RAD／敏捷開發（Agile/Scrum）／DevOps／自動化測試／Low-Code 與 No-Code 平台、行動應用開發。 |
| `MIS-14` | `資訊系統專案管理與商業評估` | Ch 14: Making the Business Case for Information Systems and Managing Projects | 14-1～14-5：資訊系統計畫、投資組合分析（Portfolio Analysis）、評分模型（Scoring Models）、成本效益與資本預算（NPV、IRR、ROI、回收期）、失控專案（Runaway Projects）與系統失敗原因、專案管理目標（範疇、時間、成本、品質、風險）、專案風險三構面（規模、結構、技術經驗）、變革管理（Change Management）與實施概念、甘特圖與 PERT／關鍵路徑法、提高使用者參與與克服抗拒。 |
| `MIS-15` | `全球資訊系統管理` | Ch 15: Managing Global Systems | 15-1～15-5：企業國際化驅動力與挑戰、全球企業策略與系統對應（國內出口商／跨國企業／特許加盟／跨國界企業；集中式／複製式／分散式／網路化系統）、全球資訊系統實施與組織協調策略、跨國計算平台整合、連線標準、數位民族主義（Digital Nationalism）與軟體在地化（Localization）。 |

---

## 二、ITC（計算機概論，共 13 個單元）

教材來源：`Computer Science- An Overview (12th Global Edition)_TOC.pdf`（Brookshear & Brylow, 12e）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `ITC-00` | `計算機科學導論` | Ch 0: Introduction | 0.1～0.4：演算法的角色、計算機發展歷史、計算機科學領域概覽、計算機科學核心主題（演算法、抽象化、資料、程式設計、網際網路、社會影響）。 |
| `ITC-01` | `資料儲存與數位表示` | Ch 1: Data Storage | 1.1～1.10：位元、布林運算與邏輯閘（AND/OR/XOR/NOT）、正反器（Flip-Flop）、十六進位、主記憶體（RAM/ROM/位址/位元組順序）、大量儲存（磁碟、光碟、SSD／快閃記憶體）、資訊位元表示（ASCII/Unicode、影像點陣與向量、音訊取樣）、二進位與進制轉換、整數表示（二補數 Two's Complement、超碼 Excess、溢位）、浮點數表示（IEEE 754、截斷誤差）、資料壓縮（RLE、Huffman、LZW、JPEG/MPEG）、通訊錯誤偵測與更正（同位元 Parity、漢明碼 Hamming Code、CRC）。 |
| `ITC-02` | `資料處理與計算機架構` | Ch 2: Data Manipulation | 2.1～2.7：計算機架構（CPU、暫存器、ALU、控制單元、匯流排、馮紐曼／儲存程式概念）、機器語言（指令格式、RISC vs CISC）、程式執行與機器週期（Fetch-Decode-Execute、時脈頻率 Clock Speed）、算術／邏輯／位移／旋轉指令、I/O 裝置通訊（控制器、DMA、記憶體映射 I/O、傳輸速率 Mbps vs MBps）、管線化（Pipelining）、多核心與多執行緒（Cores & Threads）、多處理器（SIMD/MIMD）、GPU／NPU 與 AI PC 異質運算架構。 |
| `ITC-03` | `作業系統` | Ch 3: Operating Systems | 3.1～3.5：作業系統演進（批次、互動、分時、多工、前景與背景工作 Foreground/Background Jobs）、作業系統架構（Shell、Kernel、檔案管理、裝置驅動、記憶體管理、虛擬記憶體 Virtual Memory、分頁 Paging、頁表 Page Table、置換 Swapping、虛擬機器 VM）、行程管理（Process、行程狀態與表、排班 Scheduling、Context Switch）、行程競爭與同步（號誌 Semaphore、臨界區間、死結 Deadlock 四條件與處理）、作業系統安全（身分認證、權限管理、稽核）。 |
| `ITC-04` | `電腦網路與網際網路` | Ch 4: Networking and the Internet | 4.1～4.5：網路基礎（LAN/MAN/WAN、拓撲、CSMA/CD、CSMA/CA、中繼器／橋接器／交換器 Switch／路由器 Router／AP、主從與 P2P）、網際網路架構（ISP、IPv4／IPv6、CIDR 子網路切割 Subnetting、私有 IP 與公有 IP、NAT、DNS、VoIP）、WWW（URL、HTML/XML、HTTP/HTTPS、前後端技術）、網際網路協定（OSI 七層與 TCP/IP 五層模型、IP 標頭與 TTL、TCP 與 UDP 差異、埠號 Port 複用、流量與壅塞控制）、網路安全（惡意程式、DoS/DDoS、防火牆／狀態檢測防火牆 Stateful Firewall、Proxy、TLS/SSL、加密與憑證）。 |
| `ITC-05` | `演算法基礎` | Ch 5: Algorithms | 5.1～5.6：演算法概念與定義、演算法表示（虛擬碼 Pseudocode、流程圖）、演算法探索與問題解決、迴圈結構（循序搜尋、插入排序、迴圈不變量）、遞迴結構（二元搜尋、遞迴函數追蹤 Recursion Tracing、呼叫堆疊）、效率與正確性（時間複雜度 Big-O、最佳／最差／平均情況、程式驗證）。 |
| `ITC-06` | `程式語言與物件導向` | Ch 6: Programming Languages | 6.1～6.7：程式語言世代與典範（指令式、宣告式、函數式、物件導向）、傳統程式設計概念（型別、變數、陣列、結構、控制流程）、程序單元（函式、區域／全域變數、傳值 Call-by-Value vs 傳址 Call-by-Reference）、語言實作（詞法／語法／語意分析、編譯器 Compiler vs 直譯器 Interpreter、連結器）、物件導向程式設計（類別與物件、封裝 Encapsulation、繼承 Inheritance、多型 Polymorphism、虛擬函式與純虛擬函式 Virtual/Pure Virtual Function、動態繫結）、並行程式設計（執行緒、鎖定）、宣告式／邏輯程式設計。 |
| `ITC-07` | `軟體工程` | Ch 7: Software Engineering | 7.1～7.9：軟體工程學科、軟體生命週期（需求、設計、實作、測試、維護）、開發方法論（瀑布式、增量、迭代、雛型法、敏捷 Agile、DevOps）、模組化（耦合 Coupling、內聚 Cohesion、資訊隱藏）、軟體工程工具（DFD、UML、設計模式、版本控制 Git 與 GitHub 工作流／分支／合併衝突／Pull Request）、品質保證（白箱與黑箱測試、邊界值分析、程式碼審查）、文件化、人機介面（HCI）、軟體所有權與授權（開源授權、專利、著作權）。 |
| `ITC-08` | `資料抽象與資料結構` | Ch 8: Data Abstractions | 8.1～8.7：基礎資料結構（陣列、串列 List、堆疊 Stack、佇列 Queue、樹 Tree、圖 Graph 與鄰接矩陣／鄰接串列）、靜態與動態配置、指標（Pointers）、基礎資料結構之記憶體實作、自訂資料型別（UDT）與抽象資料型別（ADT）、類別與物件封裝、機器語言層級指標概念。 |
| `ITC-09` | `資料庫系統` | Ch 9: Database Systems | 9.1～9.7：資料庫基礎（綱要 Schema、三層架構、DBMS）、關聯式模型（鍵值：超鍵 Superkey／候選鍵／主鍵 PK／外鍵 FK、關聯代數、SQL 查詢 [SELECT/JOIN/GROUP BY/HAVING/子查詢/彙總]、ER 模型、正規化與反正規化 Normalization/Denormalization、星狀與雪花綱要 Star/Snowflake Schema）、物件導向資料庫、資料庫完整性（交易 Transaction、ACID、並行控制／鎖定／2PL、復原與異動備份）、傳統檔案結構（循序／索引／雜湊檔）、資料探勘、資料庫社會影響。 |
| `ITC-10` | `電腦圖學` | Ch 10: Computer Graphics | 10.1～10.6：電腦圖學範疇（2D/3D）、3D 圖學管線、幾何建模（多邊形網格）、彩現（Rendering：裁剪、掃描轉換、著色 Shading、隱藏面消除 Z-Buffer）、全域照明（光線追蹤 Ray Tracing、輻射度 Radiosity）、電腦動畫。 |
| `ITC-11` | `人工智慧` | Ch 11: Artificial Intelligence | 11.1～11.7：智慧與機器（圖靈測試、智慧代理人）、感知（影像處理、電腦視覺、自然語言處理 NLP）、推論與搜尋（產生式系統、搜尋樹、啟發式搜尋、Minimax）、機器學習（監督／非監督式學習、線性迴歸與羅吉斯迴歸 Linear/Logistic Regression、分類與決策樹）、人工神經網路（感知器、反向傳播、深度學習、大型與小型語言模型 LLM/SLM）、機器人學、AI 倫理與社會後果。 |
| `ITC-12` | `計算理論與密碼學` | Ch 12: Theory of Computation | 12.1～12.6：可計算函數、圖靈機（Turing Machine）與邱奇-圖靈論題、通用程式語言、不可計算函數與停機問題（Halting Problem）、問題複雜度（P、NP、NP-Complete、難解問題）、公鑰密碼學與資料安全基礎（對稱 vs 非對稱加密、RSA、雜湊 Hashing vs 編碼 Encoding vs 加密 Encryption 之比較）。 |

---

## 三、DS（資料結構與演算法，共 36 個單元）

教材來源：`Introduction to Algorithms_TOC.pdf`（CLRS, 4th Ed.）

### Part I：基礎理論（Foundations）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-01` | `演算法與計算角色` | Ch 1: The Role of Algorithms in Computing | 1.1～1.2：演算法定義、計算問題、演算法作為核心技術與系統效能瓶頸。 |
| `DS-02` | `基本排序與演算法分析入門` | Ch 2: Getting Started | 2.1～2.3：插入排序（Insertion Sort）、迴圈不變量（Loop Invariant）正確性證明、演算法時間分析（最差／平均情況）、演算法設計與合併排序（Merge Sort）。 |
| `DS-03` | `漸近符號與時間複雜度` | Ch 3: Characterizing Running Times | 3.1～3.3：漸近符號 $O, \Omega, \Theta, o, \omega$ 正式定義與性質、函數成長率比較、常見對數／指數／階乘函數與複雜度估算。 |
| `DS-04` | `分治法與遞迴式求解` | Ch 4: Divide-and-Conquer | 4.1～4.7：方陣乘法與 Strassen 演算法、求解遞迴式之代換法（Substitution Method）、遞迴樹法（Recursion-Tree Method）、主定理（Master Method）、連續主定理與 Akra-Bazzi 方法。 |
| `DS-05` | `機率分析與隨機演算法` | Ch 5: Probabilistic Analysis and Randomized Algorithms | 5.1～5.4：雇用問題（Hiring Problem）、指示隨機變數（Indicator Random Variables）、隨機演算法與均勻隨機排列。 |

### Part II：排序與順序統計量（Sorting and Order Statistics）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-06` | `堆積排序與優先佇列` | Ch 6: Heapsort | 6.1～6.5：二元堆積（Max-Heap / Min-Heap）結構與陣列表示、維持堆積性質（Heapify）、線性時間建堆（Build-Heap $O(n)$）、堆積排序（Heapsort $O(n\log n)$，不穩定）、優先佇列（Priority Queue：Insert、Extract-Min/Max、Decrease/Increase-Key）與常見應用（排班、Dijkstra、Huffman）。 |
| `DS-07` | `快速排序` | Ch 7: Quicksort | 7.1～7.4：快速排序與分割（Partition：Lomuto/Hoare）、最佳／最差／平均效能分析、隨機化快速排序（Randomized Quicksort）、樞軸選擇與尾遞迴優化。 |
| `DS-08` | `線性時間排序與排序下界` | Ch 8: Sorting in Linear Time | 8.1～8.4：比較排序決策樹下界 $\Omega(n\log n)$、計數排序（Counting Sort）、基數排序（Radix Sort）、桶排序（Bucket Sort）；**含資管所常考延伸**：外部合併排序（External Merge Sort / $k$-way merge pass 數計算）、各排序演算法穩定性（Stability）與空間複雜度總比較。 |
| `DS-09` | `中位數與順序統計量` | Ch 9: Medians and Order Statistics | 9.1～9.3：同時求最大與最小值、期望線性時間選擇演算法（Randomized-Select）、最差情況線性時間選擇（Median of Medians / BFPRT）。 |

### Part III：核心資料結構（Data Structures）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-10` | `基礎資料結構` | Ch 10: Elementary Data Structures | 10.1～10.3：陣列、矩陣（含稀疏矩陣、正交串列 Orthogonal Lists）、堆疊（Stack，含中序／前序／後序轉換與求值）、佇列（Queue、環狀佇列、Deque）、鏈結串列（單向／雙向／環狀 Linked List）、有根樹表示法（Left-Child Right-Sibling）與二元樹走訪（Preorder/Inorder/Postorder/Level-order、由走訪序列還原樹、Threaded Binary Tree）。 |
| `DS-11` | `雜湊表` | Ch 11: Hash Tables | 11.1～11.5：直接定址表、鏈結法（Separate Chaining / Open Hashing）、雜湊函數（除法、乘法、全域雜湊）、開放定址法（Open Addressing / Closed Hashing：線性探測、二次探測、雙重雜湊）、負載因子（Load Factor）、叢集效應（Clustering）與 Rehash。 |
| `DS-12` | `二元搜尋樹` | Ch 12: Binary Search Trees | 12.1～12.3：二元搜尋樹（BST）性質、查詢（Search、Minimum、Maximum、Successor、Predecessor）、插入與刪除（含雙子節點替換策略）、樹高與退化分析。 |
| `DS-13` | `紅黑樹與平衡搜尋樹` | Ch 13: Red-Black Trees | 13.1～13.4：紅黑樹（Red-Black Tree）五大性質與黑高、左旋／右旋（Rotations）、紅黑樹插入與刪除修正；**含資管所常考平衡樹**：AVL 樹（平衡因子、LL/RR/LR/RL 旋轉、最少節點費氏數列）、伸展樹（Splay Tree）、Treap。 |

### Part IV：進階設計與分析技術（Advanced Design and Analysis Techniques）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-14` | `動態規劃` | Ch 14: Dynamic Programming | 14.1～14.5：切鋼條（Rod Cutting）、矩陣鏈乘積（Matrix-Chain Multiplication）、動態規劃要素（最佳子結構、重疊子問題、記憶化 Memoization）、最長共同子序列（LCS）、最佳二元搜尋樹（Optimal BST）；含經典 0/1 背包、編輯距離、LIS 等 DP 設計。 |
| `DS-15` | `貪婪演算法` | Ch 15: Greedy Algorithms | 15.1～15.4：活動選擇問題（Activity Selection）、貪婪選擇性質與正確性證明、霍夫曼編碼（Huffman Codes）、離線快取（Offline Caching / Belady's Algorithm）；含分數背包、工作排程。 |
| `DS-16` | `攤銷分析` | Ch 16: Amortized Analysis | 16.1～16.4：聚合分析（Aggregate Analysis）、記帳法（Accounting Method）、勢能法（Potential Method）、動態陣列（Dynamic Tables）、二進位計數器、以兩個堆疊實作佇列的攤銷複雜度。 |

### Part V：進階資料結構（Advanced Data Structures）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-17` | `擴充資料結構` | Ch 17: Augmenting Data Structures | 17.1～17.3：動態順序統計樹（Order-Statistic Tree）、擴充資料結構四步驟、區間樹（Interval Tree）；含線段樹（Segment Tree）與樹狀陣列（Fenwick/BIT）。 |
| `DS-18` | `B 樹與多路搜尋樹` | Ch 18: B-Trees | 18.1～18.3：B 樹定義、最小度數與樹高、搜尋／節點分裂（Split）／插入、刪除與合併／借鍵；**含資管所常考多路樹**：B+ 樹、2-3 樹、2-3-4 樹。 |
| `DS-19` | `互斥集合` | Ch 19: Data Structures for Disjoint Sets | 19.1～19.4：互斥集合操作（Make-Set、Union、Find-Set / Union-Find）、鏈結串列表示、互斥集合森林、按秩合併（Union by Rank）與路徑壓縮（Path Compression）、反阿克曼函數 $\alpha(n)$ 分析。 |

### Part VI：圖形演算法（Graph Algorithms）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-20` | `基礎圖形演算法` | Ch 20: Elementary Graph Algorithms | 20.1～20.5：圖的表示法（鄰接串列、鄰接矩陣）、廣度優先搜尋（BFS）、深度優先搜尋（DFS、發現／完成時間、邊分類：樹邊／回邊／前向邊／交叉邊）、拓撲排序（Topological Sort / DAG 判環）、強連通元件（Strongly Connected Components / SCC）；含連通性（強／弱連通）、關節點（Articulation Points）、尤拉與漢米爾頓路徑。 |
| `DS-21` | `最小生成樹` | Ch 21: Minimum Spanning Trees | 21.1～21.2：最小生成樹切割性質（Cut Property）與安全邊、Kruskal 演算法、Prim 演算法及其在不同優先佇列下的時間複雜度。 |
| `DS-22` | `單源最短路徑` | Ch 22: Single-Source Shortest Paths | 22.1～22.5：鬆弛操作（Relaxation）、Bellman-Ford 演算法與負權重環偵測、DAG 單源最短路徑、Dijkstra 演算法（非負權重限制與複雜度）、差分約束系統、最短路徑性質證明。 |
| `DS-23` | `全點對最短路徑` | Ch 23: All-Pairs Shortest Paths | 23.1～23.3：最短路徑與矩陣乘法、Floyd-Warshall 演算法與遞移閉包（Transitive Closure）、稀疏圖之 Johnson 演算法（重新賦權）。 |
| `DS-24` | `最大流量問題` | Ch 24: Maximum Flow | 24.1～24.3：流網路（Flow Networks）、殘餘網路、增廣路徑（Augmenting Path）、最大流最小割定理（Max-Flow Min-Cut）、Ford-Fulkerson 與 Edmonds-Karp 演算法、利用最大流解最大二分圖匹配。 |
| `DS-25` | `二分圖匹配` | Ch 25: Matchings in Bipartite Graphs | 25.1～25.3：最大二分圖匹配（Hopcroft-Karp）、穩定婚姻問題（Stable-Marriage / Gale-Shapley）、指派問題與匈牙利演算法（Hungarian Algorithm）。 |

### Part VII：精選專題（Selected Topics）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書各節） |
| :--- | :--- | :--- | :--- |
| `DS-26` | `平行演算法` | Ch 26: Parallel Algorithms | 26.1～26.3：Fork-Join 平行模型、工作量（Work）／跨度（Span）／平行度與加速比、平行矩陣乘法、平行合併排序。 |
| `DS-27` | `線上演算法` | Ch 27: Online Algorithms | 27.1～27.3：競爭分析（Competitive Analysis）、等待電梯／租雪橇問題、搜尋串列維護（Move-to-Front）、線上快取置換（LRU/FIFO/Marking）。 |
| `DS-28` | `矩陣運算演算法` | Ch 28: Matrix Operations | 28.1～28.3：線性聯立方程組求解（LUP 分解）、矩陣求逆、對稱正定矩陣與最小平方法近似。 |
| `DS-29` | `線性規劃` | Ch 29: Linear Programming | 29.1～29.3：線性規劃標準型與鬆弛型、單純形法（Simplex Algorithm）、將最短路徑／最大流等問題建模為線性規劃、對偶理論（Duality）。 |
| `DS-30` | `多項式與快速傅立葉轉換` | Ch 30: Polynomials and the FFT | 30.1～30.3：多項式係數與點值表示法、離散傅立葉轉換（DFT）與快速傅立葉轉換（FFT）、FFT 電路。 |
| `DS-31` | `數論演算法` | Ch 31: Number-Theoretic Algorithms | 31.1～31.8：基礎數論、最大公因數與擴展歐幾里得演算法（GCD）、模算術、模線性方程、中國餘數定理（CRT）、快速模冪運算、RSA 公鑰加密演算法、質數測試（Miller-Rabin）。 |
| `DS-32` | `字串比對與字串結構` | Ch 32: String Matching | 32.1～32.5：暴力字串比對、Rabin-Karp 演算法、有限自動機字串比對、KMP（Knuth-Morris-Pratt）演算法與失敗函數、後綴陣列（Suffix Arrays）；**含資管所常考延伸**：字典樹（Trie）、後綴樹（Suffix Tree）、Boyer-Moore。 |
| `DS-33` | `機器學習演算法` | Ch 33: Machine-Learning Algorithms | 33.1～33.3：分群演算法（Clustering / $k$-means）、乘法權重更新演算法（Multiplicative-Weights）、梯度下降法（Gradient Descent）。 |
| `DS-34` | `NP 完全性與計算複雜度` | Ch 34: NP-Completeness | 34.1～34.5：多項式時間類別 P、多項式時間驗證類別 NP、co-NP、NP-Hard 與 NP-Complete 關係、多項式時間歸約（Reducibility）、NP 完全性證明與經典 NPC 問題（SAT、3-SAT、Clique、Vertex Cover、Hamiltonian Cycle、TSP、Subset Sum、Partition）。 |
| `DS-35` | `近似演算法` | Ch 35: Approximation Algorithms | 35.1～35.5：近似比（Approximation Ratio）、頂點覆蓋 2-近似、三角不等式旅行推銷員問題（Metric TSP）、集合覆蓋（Set Cover）、隨機化與線性規劃取整近似、子集合和 FPTAS。 |

### Part VIII：數學附錄（Appendix: Mathematical Background）

| 單元編碼 | 標準單元小標 | 英文原章名（TOC） | 詳細學習內容與判定依據（對應原書附錄 A–D） |
| :--- | :--- | :--- | :--- |
| `DS-APP` | `離散數學與基礎數學工具` | Appendix A–D: Mathematical Background | A 級數求和與估界、B 集合／關係／函數／圖與樹基本計數性質（如完全圖最多邊數、連通圖最少邊數、度數和定理）、C 排列組合與離散機率分布、D 矩陣基礎性質。 |

---

## 四、易混淆單元與跨科消歧義指南

為確保不同模型與 subagents 標註一致，遇見以下常見邊界題目時，請嚴格依此表判斷：

| 常見考題情境 | 應優先選用的標準單元小標 | 判別理由 |
| :--- | :--- | :--- |
| 資料庫／SQL／ERD／正規化 出現在 `MIS` 卷 vs `ITC` 卷 | `MIS` 卷標 `資料庫與商業智慧基礎`<br>`ITC` 卷標 `資料庫系統` | 優先對應試卷考科的專屬教材單元；若 `MIS` 卷同時問商業分析／資料倉儲仍歸 `資料庫與商業智慧基礎`（涉及決策儀表板／BSC 則可加標 `決策支援與商業分析`）。 |
| 電腦網路／IPv4·IPv6／TCP·UDP／防火牆 出現在 `MIS` 卷 vs `ITC` 卷 | `MIS` 卷標 `電信、網際網路與無線科技`（資安面加 `資訊安全與系統控制`）<br>`ITC` 卷標 `電腦網路與網際網路` | 依考科歸屬分流，維持單科題庫查詢精準度。 |
| 人工智慧／LLM／GenAI／機器學習 出現在三科不同試卷 | `MIS` 卷標 `知識管理與人工智慧應用`（涉及 AI 攻擊如 Prompt Injection / Data Poisoning 加標 `資訊安全與系統控制`；涉及商業競爭動機加標 `資訊系統、組織與競爭策略`）<br>`ITC` 卷標 `人工智慧`（涉及 AI PC 硬體加標 `資料處理與計算機架構`）<br>`DS` 卷標 `機器學習演算法` | 依試卷考科與考查面向精準對應，跨面向則採多單元標註。 |
| UML／軟體開發流程／測試／Git 出現在 `MIS` 卷 vs `ITC` 卷 | `MIS` 卷標 `資訊系統建置與開發`（專案時程／風險／評估加 `資訊系統專案管理與商業評估`）<br>`ITC` 卷標 `軟體工程` | Method Stub、UML、Low-Code/No-Code、系統安裝策略在 MIS 對應 Ch 13；Git/GitHub 與測試在 ITC 對應 Ch 7。 |
| 基礎資料結構／佇列堆疊／鄰接矩陣 出現在 `ITC` 卷 vs `DS` 卷 | `ITC` 卷標 `資料抽象與資料結構`<br>`DS` 卷標 `基礎資料結構`（圖形表示與走訪則標 `基礎圖形演算法`） | 依考科歸屬分流。 |
| `ITC` 卷考查完整演算法實作（例如修課拓撲排序判環） | 優先標 `演算法基礎, 資料抽象與資料結構`；若題目明確考高階圖論或 DP 技巧，可加標 `基礎圖形演算法` 或 `動態規劃` | `ITC` 卷以 `ITC-*` 為主軸，必要時允許跨科輔標（建庫時列為 `review` 備查）。 |
| 雜湊（Hashing）、編碼（Encoding）與加密（Encryption）比較 | `ITC` 卷標 `計算理論與密碼學`（若偏網路傳輸安全加標 `電腦網路與網際網路`）<br>`DS` 卷若考雜湊表衝突處理標 `雜湊表`，若考 RSA 數論標 `數論演算法` | 區分「密碼學雜湊 vs 資料結構雜湊表」。 |
| AVL 樹／Splay 樹／2-3 樹／B+ 樹／外部排序／Trie（CLRS 延伸常考題） | AVL/Splay → `紅黑樹與平衡搜尋樹`；2-3/2-3-4/B+ 樹 → `B 樹與多路搜尋樹`；外部合併排序 → `線性時間排序與排序下界`；Trie／Suffix Tree → `字串比對與字串結構`；稀疏矩陣／正交串列 → `基礎資料結構` | 統一收斂至最對應的 CLRS 章節單元，避免自造白名單外標籤。 |
| 圖的基本計數公式（最大邊數、最少邊數、最小度數） | `基礎圖形演算法, 離散數學與基礎數學工具` | 同時對應圖論基礎與附錄 B.4 圖論數學性質。 |
| 兩個堆疊實作佇列的攤銷複雜度 | `基礎資料結構, 攤銷分析` | 典型一題雙單元（資料結構實作 + 攤銷分析）。 |

---

## 五、所有允許使用的 64 個標準單元小標（白名單速查，供腳本驗證用）

```text
數位企業與資訊系統導論
全球電子化企業與協同合作
資訊系統、組織與競爭策略
資訊系統的倫理與社會議題
資訊科技基礎設施與新興科技
資料庫與商業智慧基礎
電信、網際網路與無線科技
資訊安全與系統控制
企業應用系統（ERP、SCM、CRM）
電子商務、數位市場與行動商務
知識管理與人工智慧應用
決策支援與商業分析
資訊系統建置與開發
資訊系統專案管理與商業評估
全球資訊系統管理
計算機科學導論
資料儲存與數位表示
資料處理與計算機架構
作業系統
電腦網路與網際網路
演算法基礎
程式語言與物件導向
軟體工程
資料抽象與資料結構
資料庫系統
電腦圖學
人工智慧
計算理論與密碼學
演算法與計算角色
基本排序與演算法分析入門
漸近符號與時間複雜度
分治法與遞迴式求解
機率分析與隨機演算法
堆積排序與優先佇列
快速排序
線性時間排序與排序下界
中位數與順序統計量
基礎資料結構
雜湊表
二元搜尋樹
紅黑樹與平衡搜尋樹
動態規劃
貪婪演算法
攤銷分析
擴充資料結構
B 樹與多路搜尋樹
互斥集合
基礎圖形演算法
最小生成樹
單源最短路徑
全點對最短路徑
最大流量問題
二分圖匹配
平行演算法
線上演算法
矩陣運算演算法
線性規劃
多項式與快速傅立葉轉換
數論演算法
字串比對與字串結構
機器學習演算法
NP 完全性與計算複雜度
近似演算法
離散數學與基礎數學工具
```
