# DRAPE 前端設計與實作規格（Claude Code / Lovable 參考）

本文件是 **DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統** 前端 UI/UX 設計與工程實作的單一真相來源。後端 FastAPI 與型別化 API Client（`frontend/src/lib/api.ts`）皆已就緒，前端請直接建構於 `frontend/` 既有 Vite + React 18 + TypeScript + Tailwind CSS v4 + Framer Motion + Lucide React 專案之上。

---

## 1. 品牌定位與視覺美學（Fashion Editorial）

- **品牌名稱**：DRAPE（英文副標 `Virtual Fitting Studio`）。舊名 StyleSync／衣見鍾情已全面停用，不得再出現在介面或文件中。
- **品牌定位**：具有精品時尚質感的虛擬試衣與個人穿搭工作室，融合時尚編輯美學與生成式 AI 技術；語調參考現代精品電商（如 COS、Totême、SSENSE、NET-A-PORTER），不以 AI 科技感為賣點。
- **品牌個性**：極簡、成熟、自然、精緻、克制，具時尚編輯感。避免刻意的中文諧音梗與空泛行銷文案。
- **核心標語**：「先試穿，再決定。」
- **語言**：所有介面文字、按鈕、提示、錯誤訊息一律使用**繁體中文（台灣慣用語）**，英文只作品牌識別與頁面雙語標題（例如「造型工作室 *Style Studio*」，英文以 Cormorant 斜體接在中文標題同一行）；**禁止在標題上方放英文小標（kicker／eyebrow）**。

### 色彩系統（已定義於 `frontend/src/index.css`）
- 主背景（米白紙感）：`#F7F5F0`（`--color-ivory`）
- 次背景（暖石灰）：`#EDEAE3`（`--color-stone-warm`）
- 主文字與主按鈕（炭黑）：`#171717`（`--color-charcoal`）
- 次要文字（暖灰）：`#6B6760`（`--color-ash`）
- 細線邊框：`#DCD7CE`（1px hairline border）
- 識別強調色（陶土紅，僅用於重要標籤、勝出徽章、滑桿手把）：`#9E4F38`（`--color-terracotta`）

### 字體排版
- **展示標題／雜誌感**：`Cormorant Garamond`（英數）＋ `Noto Serif TC`（中文），`font-family: var(--font-serif-editorial)`
- **正文與操作介面**：`Noto Sans TC`，`font-family: var(--font-sans-ui)`，字重克制（400/500）。欄位標籤用 `.eyebrow`（12px、暖灰、中文不加字距）；只有純英文說明（如 `BEFORE`／`AFTER`）使用 `.caption-latin` 大寫寬字距。
- **品牌字標**：`.wordmark`，Cormorant Garamond 600、全大寫 `DRAPE`、字距 0.28em（右側以負 margin 補回尾端字距）。
- Cormorant 預設為舊式數字，`.font-editorial` 已強制 `lining-nums`，避免 `V3`、分數看起來像下標。

### 嚴格禁止（Anti-Patterns）
- 禁止任何紫藍漸層、霓虹光暈或典型 SaaS AI 模板感。
- 禁止過度使用玻璃擬態（`backdrop-blur`）與大圓角卡片堆疊（請使用 `rounded-none` 或微圓角 `rounded-[2px]`，搭配 1px 細線隔間）。
- 禁止大量 Emoji（請改用細線條 `lucide-react` 圖示，strokeWidth `1.5`）。
- 禁止任何無法實際操作的裝飾性按鈕或假數據。
- 禁止冗長首頁行銷文案：進入網站即直接呈現「虛擬試衣間」工作區，讓使用者 5 秒內可上傳圖片操作。
- 禁止 AI 星星、魔法棒圖示與「一鍵」「解鎖」「賦能」類行銷用語；禁止單側色條（border-left 強調條）。

---

## 2. 導覽列與全站狀態

### 頂部固定導覽列（桌機單行 64px；手機兩列：品牌列＋可橫向捲動的頁籤列，下緣 1px `#DCD7CE`）
- 左側：品牌字標 `DRAPE`（`.wordmark`）＋ Cormorant 斜體副標 `Virtual Fitting Studio`（手機隱藏副標）；點擊回到虛擬試衣間。
- Favicon：`frontend/public/favicon.svg`，米白底炭黑襯線 D 字＋陶土紅細線。
- 頁尾：字標＋正式專題名稱＋「生成結果與穿搭建議僅供參考；照片與紀錄只存在本機。」
- 中間 5 個主要頁籤（底部細底線指示作用中狀態）：
  1. `試穿`（Try-On）
  2. `造型`（Style Studio）
  3. `穿搭比較`（Outfit Battle）
  4. `紀錄`（Gallery；「收藏」只用於愛心按鈕）
  5. `實驗室`（Generation Lab）
- 右側：後端連線與模型狀態精簡指示（呼叫 `api.health()`）：
  - 若 `api_key_configured === false`，頂部顯示一條低調陶土色提醒條，提示於 `backend/.env` 填入 `KIE_API_KEY` 或 `GEMINI_API_KEY` 後重啟後端。
  - 紀錄筆數於切換頁籤時重新讀取。

---

## 3. 五大工作區詳細設計

所有頁面請直接呼叫 `frontend/src/lib/api.ts` 中的方法，禁止自行硬編碼 URL 或繞過既有型別。

### 3.1 虛擬試衣間 Try-On（預設首頁）
- **雙欄編輯室佈局（桌機 5:7，手機單欄）**：
  - **左欄（控制與輸入區）**：
    - 兩個大面積圖片上傳框：`人物照（半身／全身）` 與 `服裝照（商品圖／平拍／網購截圖）`。
    - **必備互動**：支援點擊選檔、拖曳檔案（Drag & Drop），以及**直接貼上剪貼簿圖片（`Ctrl+V` / `paste` 事件）**（點擊聚焦哪一格就貼進哪一格，或預設未填的那一格）。
    - **Prompt Engineering 版本選擇器**：從 `api.meta().tryon_prompt_versions` 動態載入 `V1`、`V2`、`V3` 與 `custom`（自訂）。提供「檢視完整 Prompt」折疊區；選 `custom` 時開放可編輯 textarea。
    - 補充穿搭微調需求（選填 `userNote`）與實驗標籤（選填 `experimentTag`，預設跟隨版本）。
    - 頁首即品牌主視覺：標題「先試穿，再決定。」＋說明「上傳你的照片和一件衣服，預覽上身效果。」＋次要連結 `探索造型`（切到造型工作室）。
    - 主流程只保留兩張照片與主按鈕；「補充穿搭需求（選填）」與「進階設定・Prompt 實驗」（V1/V2/V3/自訂、檢視完整 Prompt、實驗標籤，預設 V3，標題列顯示目前版本）各自收合，確保購物者不必先理解 Prompt 術語。
    - 主操作按鈕（炭黑實底）：`開始試穿`；生成中顯示掃描線與「已經過 N 秒」（不顯示估計剩餘時間），按鈕停用避免重複送出；失敗時顯示錯誤訊息、`重試` 按鈕，並提示已上傳照片仍保留。
  - **右欄（大型展示與分析舞台）**：
    - 桌機雙欄 `minmax(0,34rem) | var(--stage-w)` 並排置中；`--stage-w = clamp(22rem, (100svh − 15rem) × 3/4, 40rem)`，1536×730 到 1920×945 不捲動即可看到整張 3:4 結果圖與工具列。造型工作室桌機版風格格改為 4 欄只顯示名稱，所選風格說明在下方一行。
    - 尚未生成時：同尺寸 3:4 框內顯示「試穿結果會出現在這裡」與 3 個步驟（手機版改自然高度）。
    - 生成完成後：
      - **Before / After 左右拖曳滑桿（CompareSlider）**：底圖為原人物照、上層為試穿結果，中央細白線與圓形手把可流暢拖曳；提供切換「對比滑桿／並排檢視／單圖檢視」。
      - 工具列：`放大檢視`、`下載圖片`（檔名 `drape_<功能>_<id>.png`）、`收藏`、`重新生成`；下方獨立一整列 `查看穿搭分析`（呼叫 `api.analyze({ recordId: record.id })`，完成後變為 `重新分析穿搭`）。
      - 生成中狀態、結果、穿搭分析面板若不在畫面上半部，出現時自動捲到可見處（尊重 prefers-reduced-motion），分析面板同時取得焦點。
      - 動態：空結果區底部淡化 `DRAPE` 大字；新結果由上往下揭開、穿搭建議卡片依序浮現、切換頁籤淡入（減少動態時停用）。
      - 頁面底部「最近試穿」橫向列（`RecentStrip`，讀 `api.listRecords({ feature: "tryon", status: "success", limit: 12 })`），可拖曳、點選載回結果。
  - 若已執行穿搭分析，直接在下方展開**結構化穿搭報告面板**：整體風格、色彩搭配、適合場合標籤、穿搭亮點、改善建議、鞋子與配件建議，底部以細字標示 `subjective_note`（AI 主觀建議聲明）。

### 3.2 AI 造型工作室 Style Studio
- **左欄**：
  - 人物照上傳框（同上，支援拖曳與剪貼簿貼圖）。
  - **8 種預設風格選擇格**（從 `api.meta().style_presets` 載入，2×4 細線格，顯示中文名稱＋簡短副標，選中時炭黑反白或陶土紅邊框）：
    日系休閒、韓系簡約、美式街頭、老錢風 Old Money、商務正式、戶外機能、極簡質感、復古 Y2K。
  - 自然語言自訂穿搭需求輸入框（`customRequest`，例如：「想找適合秋天去京都咖啡廳的溫暖大地色層次穿搭」）。
  - 主按鈕：`生成造型`。
- **右欄**：
  - 同樣支援 **Before / After 滑桿**、放大檢視、收藏、下載、重新生成、以及 `查看穿搭分析`。

### 3.3 穿搭對決 Outfit Battle（創意亮點頁）
- **上方設定區**：
  - 場合選擇（從 `api.meta().battle_occasions` 載入：約會、求職面試、朋友聚餐、出國旅遊、日常通勤＋自訂場合輸入框）。
  - **2 至 3 套穿搭候選區**：支援直接上傳 2–3 張穿搭照，**也支援點擊「從我的生成歷史挑選」**（呼叫 `api.listRecords()` 挑選既有 `tryon` / `style_makeover` 成果，透過 `recordIds` 送給 `api.battle()`）。
  - 主按鈕：`開始比較`。
- **結果展示區（Structured Output 精緻版面）**：
  - **勝出推薦橫幅**：醒目標示「推薦穿搭 #N　場合・X」與 `winner_reason`、`styling_tip`，橫幅內附一行簡短主觀聲明。
  - 整頁限制 `max-w-5xl` 置中，「從我的生成歷史挑選」改為候選格中與上傳框同尺寸的格子；評測卡片圖片高度 `min(48vh, 480px)`，讓分數條不需大幅捲動。
  - **2–3 欄並排評測卡片**：對應各套穿搭照片、稱呼（`outfit_label`）、風格摘要、兩條細長分數條（場合適合度 `X / 10`、視覺協調性 `X / 10`）、優點與相對弱點。
  - **必要聲明區塊**：顯眼但優雅地呈現 `subjective_disclaimer`，強調評分為 AI 主觀參考建議，非客觀時尚標準。

### 3.4 生成紀錄 Gallery
- 頂部篩選列：全部 / 收藏 / 試穿 / 造型 / 穿搭建議 / 穿搭比較；按「選取比較」進入多選。
- 雜誌風瀑布／等比例圖格（3:4 比例大圖展示），每張卡片顯示：功能標籤、模型名、版本標籤、時間、收藏按鈕、放大檢視、下載、刪除。
- 若 `record.is_offline_demo === true`，角標清楚標示「離線預生成示範」，絕不冒充即時生成。
- 勾選 2–3 張時，底部浮現精簡操作條：`並排比較`（開啟全螢幕對照 Modal）或 `比較穿搭`。

### 3.5 生成實驗室 Generation Lab（期末報告專用）
- **目的**：讓使用者直接截圖放進期末 PDF 報告，並完整驗證 V1 / V2 / V3 Prompt Engineering 差異。
- **頂部工具列**：
  - 篩選（功能、實驗標籤 `V1`/`V2`/`V3`、成功/失敗狀態）。
  - `並排對照已勾選實驗（2–3 筆）`：開啟專屬「Prompt 版本對照模式」，橫向並排顯示 V1 / V2 / V3 的生成結果圖、完整 Prompt 差異、耗時、與使用者反思備註，**版面乾淨留白、適合直接截圖放入期末報告**。欄位一律依標籤排序（V1 → V2 → V3），右上角帶 `DRAPE` 字標；第一欄為基準版本，其餘每欄「相較左側前一版新增」的 Prompt 行以 20% 陶土色底＋中等字重標示。
  - `匯出 Markdown`（導向 `api.exportLabUrl("markdown")`）與 `匯出 JSON`（導向 `api.exportLabUrl("json")`）。
  - `清除本機紀錄`（附二次確認 Modal，呼叫 `api.clearAllRecords()`）。
- **每筆紀錄卡片（表格／展開式）**：
  - 顯示：生成時間、功能、實際模型名稱（`model_name`）、狀態（成功／失敗）與耗時（`duration_ms` ms）、輸入縮圖與輸出縮圖、使用者原始需求。
  - **實驗標籤快速編輯**（一鍵點選 `V1` / `V2` / `V3` 或自訂文字，呼叫 `api.updateRecord`）。
  - **完整送出 Prompt**：預設折疊 3 行，提供 `展開全文` 與 `複製 Prompt` 按鈕。
  - **使用者反思與備註**：內嵌可編輯 textarea＋失焦或按鈕儲存（`api.updateRecord`），方便記錄人物一致性、衣物還原度、背景保留與瑕疵觀察。
  - 安全提醒註腳：「所有紀錄僅存於本機 SQLite，絕不含 API Key 或敏感憑證。」

---

## 4. 共用元件建議清單（`frontend/src/components/`）
1. `ImageDropzone.tsx`：支援拖曳、點擊選檔、剪貼簿貼上、預覽與清除。
2. `CompareSlider.tsx`：Before / After 互動滑桿（支援滑鼠與觸控拖曳、鍵盤左右鍵微調）。
3. `LightboxModal.tsx`：全螢幕大圖檢視＋下載＋基本資訊。
4. `AnalysisPanel.tsx`：P0-3 Structured Output 穿搭分析精緻排版。
5. `LabCompareModal.tsx`：V1 / V2 / V3 並排對照專區（報告截圖優化版面）。
6. `PageHeader.tsx`：中文標題＋一句說明的頁首（不加英文副標）。
7. `ResultStage.tsx`：試衣間與造型工作室共用的結果舞台、生成中、錯誤與空狀態。

---

## 5. 驗收檢查表（交給 Claude Code 完成後逐項確認）
- [ ] `npm run build`（含 `tsc -b`）零錯誤通過。
- [ ] 5 個工作區皆可流暢切換，無裝飾性無效按鈕。
- [ ] Try-On 支援拖曳與 `Ctrl+V` 貼圖，並可切換 V1/V2/V3 與自訂 Prompt。
- [ ] Before / After 滑桿、Lightbox 放大、收藏、刪除、匯出 Markdown/JSON 皆正常運作。
- [ ] Outfit Battle 與穿搭分析明確顯示 AI 主觀建議聲明。
- [ ] 1440×900、1280×720、768×1024、390×844 皆無破版或水平溢位。
- [ ] 介面、Metadata、Favicon、下載檔名皆無舊品牌名稱。
