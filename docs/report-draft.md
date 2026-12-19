# DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統

- Demo 介紹影片（3 分鐘內 YouTube 連結）：https://youtu.be/ZUz6ev5_oPI
- 專案原始碼：https://github.com/bc-huangg/drape
- 課程：1151-T05006 生成式AI：文字與圖像生成的原理與實務
- 學生：黃邦宸

---

## 一、專案目的與系統定位

線上選購服飾時，消費者常見三項困擾：無法評估單品穿在自己身形上的實際比例、缺乏不同風格的搭配參考，以及在面試或約會前難以於多套候選穿搭間做出決定。一般生圖或聊天工具雖可執行換裝任務，但使用者須反覆貼上參考圖與長篇限制指令，對話紀錄覆蓋後也不易回溯比較各版 Prompt 的效果。因此，本專題開發本機 Web App「DRAPE」，將多模態圖像生成、結構化視覺分析與實驗紀錄整合至單一介面。

| 比較面向 | 一般生圖工具或聊天介面 | DRAPE 虛擬試穿工作台 |
| --- | --- | --- |
| 試穿操作流程 | 每次須重新上傳兩張圖片並輸入保留人物與背景的限制條件。 | 支援拖曳與剪貼簿貼圖，內建 V1 至 V3 模板及 Before/After 滑桿對照。 |
| 穿搭分析輸出 | 以自由段落文字呈現，欄位不固定，可能遺漏配件或風險說明。 | 指定 JSON Schema 並以 Pydantic 驗證，穩定輸出配色、場合、優缺點與配件建議。 |
| 多套穿搭比較 | 不易在同一畫面並排比較各套分數與場合適配理由。 | 可輸入 2 至 3 套穿搭與指定場合，輸出評分表、推薦理由及 AI 主觀建議聲明。 |
| 實驗可重現性 | 紀錄散落於對話串中，難以對照不同版本的 Prompt 與耗時。 | 內建 AI Generation Lab 自動存入 SQLite，支援並排比較與撰寫觀察備註。 |

---

## 二、生成式 AI 模型與 API 供應商選擇

系統將圖像生成與視覺理解分析分開選擇模型，並於後端抽象出 Provider 介面層，日後僅需調整 `backend/.env` 即可切換備援供應商，無須修改前端或資料庫結構。

| 功能項目 | 採用模型 | 呼叫方式 | 選用原因與實測耗時 |
| --- | --- | --- | --- |
| AI 虛擬試穿 | `seedream-5-0-flash`（APIMart） | Async API 與動態間隔 Polling，1K 解析度 | 支援人物與衣物雙圖參考，臉部與布料細節穩定；實測單次 10.8 至 13.3 秒。 |
| AI 一鍵風格改造 | `seedream-5-0-flash`（APIMart） | 單張人物參考圖搭配預設風格或自然語言指令 | 與試穿共用 Prompt 引擎與 HTTP Connection Pool；實測單次 8.4 至 11.4 秒。 |
| AI 穿搭分析 | `gemini-4-hydrogen`（Google Gemini 直連） | `google-genai` SDK，帶入 JSON Schema 並以 Pydantic 驗證 | 多模態理解穩定且原生支援結構化輸出；實測單次約 13.9 秒。 |
| AI 穿搭對決 | `gemini-4-hydrogen`（Google Gemini 直連） | 一次輸入 2 至 3 張穿搭照與場合，輸出評分與推薦 JSON | 可同時比較多套穿搭並附上主觀聲明；實測 3 套對決約 19.2 秒。 |

開發初期測試 Google AI Studio 免費方案時，生圖模型額度為 0（HTTP 429），故先改接 `kie.ai`；後續於錄製展示影片期間用完 `kie.ai` 免費方案的檔案上傳額度（30 檔／30 天），最終改採 APIMart 生圖搭配 Google Gemini 直連分析。目前資料庫中的 12 筆紀錄均由最終架構重新產生。

---

## 三、開發重點與 Prompt 調整過程

### 3.1 實驗設計與關鍵英文指令差異

虛擬試穿的主要風險在於模型修改了不應變動的臉部、背景或非目標衣物。本實驗採用相同的人物照、風衣商品圖與模型參數，僅變更 Prompt 版本（V1、V2、V3）進行單變因對照；完整英文 Prompt 置於 `backend/app/prompts.py` 與 Generation Lab 紀錄。

| 版本 | 關鍵英文指令摘錄 | 設計意圖 |
| --- | --- | --- |
| V1 基礎版 | `Please dress the person in Image 1 with the clothing from Image 2 and generate a realistic photo.` | 基準對照組，觀察模型在最低限制下的預設行為。 |
| V2 人物一致性版 | `Strictly preserve the person's exact face, ... pose from Image 1.` / `Keep ... non-replaced items (such as shoes, bags, or accessories ...) unchanged.` | 鎖定臉部、髮型、姿勢、背景與部分配件，但未明確涵蓋褲裝。 |
| V3 精細控制版 | `Faithfully retain the garment's exact silhouette, neckline, sleeve length, cut, color shade, fabric texture ...` / `Keep the entire background, floor, framing, and unedited clothing parts from Image 1 untouched.` | 強化衣物細節、垂墜光影與遮擋，並改以涵蓋式約束保留所有未被編輯的衣物部位。 |

### 3.2 風衣試穿對照實測

實驗條件為同一張虛構人物照（白 T 恤、淺藍直筒牛仔褲與白色球鞋，米灰色攝影棚背景）、同一張卡其色雙排扣風衣商品圖，使用 `seedream-5-0-flash`、1K 解析度。

| 原始人物照 | 衣物商品圖 | V1 基礎版 | V2 人物一致性版 | V3 精細控制版 |
| --- | --- | --- | --- | --- |
| ![人物](images/exp-person.jpg) | ![風衣](images/exp-garment-trench.jpg) | ![V1](images/exp-v1.jpg) | ![V2](images/exp-v2.jpg) | ![V3](images/exp-v3.jpg) |

| 比較面向 | V1 基礎版 | V2 人物一致性版 | V3 精細控制版 |
| --- | --- | --- | --- |
| 人物一致性（臉部、髮型、站姿） | 臉部、髮型與站姿大致保留。 | 臉部、髮型與站姿保留良好。 | 臉部、髮型與站姿保留良好。 |
| 衣物還原與原穿搭保留 | 風衣雙排扣、腰帶與袖扣帶有還原，但牛仔褲被移除，下半身直接露出雙腿。 | 風衣還原度與 V1 相近；因未點名褲子，牛仔褲仍被移除。 | 風衣細節完整還原，牛仔褲與白鞋皆保留，僅替換外套。 |
| 背景與光影 | 背景、地面陰影與構圖均保留一致，垂墜感自然。 | 同左。 | 同左，風衣下擺與牛仔褲銜接自然。 |
| 生成耗時與已知瑕疵 | 10,780 ms，成功（原白 T 恤內搭消失）。 | 10,810 ms，成功（原白 T 恤內搭消失）。 | 13,342 ms，成功（多約 2.5 秒；白 T 恤仍消失）。 |

### 3.3 觀察結論與跨單品測試（Generalization Test）

1. 三版輸出的人物五官與背景差異有限，顯示模型底層的人物外觀一致性（Identity Preservation）已具可用水準，實際影響試穿品質的關鍵在於未指定衣物是否被連帶移除。
2. V2 採用列舉式寫法列出鞋子、包包與配件，卻因遺漏褲子導致牛仔褲消失；V3 改寫為涵蓋式描述（所有未編輯衣物部位保持不變）後，才穩定保留下半身穿著。
3. V3 的 Prompt 長度較高，單次生成耗時增加約 2.5 秒，但在減少重複抽卡失敗的前提下，整體使用體驗較佳，因此設為系統預設版本。
4. 三版皆出現風衣領口原本的白 T 恤內搭消失、直接露出皮膚的瑕疵，顯示現行 Prompt 尚須補充內搭與外套層次關係，列為後續 V4 的改進方向。

為確認 V3 約束並非僅適用於風衣，本專題另以同一位人物測試黑色騎士皮夾克與酒紅色麻花針織衫，兩次結果皆完整保留牛仔褲與白鞋，皮革反光與針織紋路亦能清楚呈現。

| V3 黑色騎士皮夾克（11,936 ms） | V3 酒紅麻花針織衫（11,964 ms） |
| --- | --- |
| ![V3 皮夾克](images/exp-v3-leather.jpg) | ![V3 針織衫](images/exp-v3-knit.jpg) |

![Generation Lab 並排對照](../design/screenshots/after/lab-compare-1440.jpg)

---

## 四、專案最終成果與操作畫面

### 4.1 虛擬試穿
![虛擬試穿](../design/screenshots/after/tryon-result-1440.jpg)

### 4.2 一鍵風格改造
![風格改造介面](../design/screenshots/after/studio-result-1440.jpg)

| 老錢風（8.6 秒） | 極簡質感（8.4 秒） | 韓系簡約（11.4 秒） | 美式街頭（11.2 秒） |
| --- | --- | --- | --- |
| ![老錢風](images/style-old-money.jpg) | ![極簡質感](images/style-minimal-luxury.jpg) | ![韓系簡約](images/style-korean-minimal.jpg) | ![美式街頭](images/style-american-street.jpg) |

### 4.3 穿搭分析（Structured Output）
![穿搭分析](../design/screenshots/after/tryon-analysis-1440.jpg)

實測紀錄取自 V3 黑色皮夾克試穿照（`gemini-4-hydrogen`，13.9 秒），輸出風格定位為「率性俐落的都會街頭風」，分析黑皮衣與淺藍丹寧的深淺對比、短版高腰比例及微 V 領線條，並提出補上合身內搭與銀扣皮帶等改善建議，末尾附上 AI 主觀評估提醒。

### 4.4 穿搭對決 Outfit Battle（約會場合 3 套實測）
![穿搭對決](../design/screenshots/after/battle-result-1440.jpg)

| 編號 | 造型名稱 | 場合契合 | 整體協調 | 評語重點 |
| --- | --- | --- | --- | --- |
| #1 | 灰階極簡俐落西裝褲裝 | 7 / 10 | 9 / 10 | 同色系比例修長，但風格偏職場，約會較有距離感。 |
| #2 | 個性黑皮衣率性丹寧裝 | 8 / 10 | 8 / 10 | 短版比例俐落，單穿層次與柔和度相對較低。 |
| #3（推薦） | 酒紅麻花針織休閒丹寧裝 | 9 / 10 | 8 / 10 | 色調溫潤襯膚色，建議前擺微紮拉高腰線。 |

### 4.5 實驗室與紀錄總覽
![Generation Lab](../design/screenshots/after/lab-1440.jpg)
![Gallery](../design/screenshots/after/gallery-1440.jpg)

---

## 五、開發問題、設計取捨與已知限制

| 問題與現象 | 採用的解法 |
| --- | --- |
| Google 免費生圖額度為 0，`kie.ai` 上傳額度用完。 | 抽象化後端 Provider 介面層，可由 `.env` 切換供應商，不改動前端或資料庫。 |
| 手機照片含 EXIF 方向資訊導致人物橫倒，大圖上傳緩慢。 | 上傳端統一以 Pillow 修正 EXIF 轉向，並等比縮小過大圖片後再存檔與送出。 |
| Async API 任務的 Polling 間隔難以兼顧速度與請求頻率。 | 實作動態間隔 Polling（0.5 秒逐步拉長至 1.2 秒）並設總等待上限，逾時回傳明確錯誤訊息。 |
| 模型偶爾回傳缺欄位或無效 JSON，導致前端渲染失敗。 | 請求時帶入 JSON Schema，回傳後以 Pydantic 驗證；失敗則記錄為錯誤狀態。 |
| 錯誤訊息可能夾帶 API 金鑰明文。 | 對外回傳前統一將金鑰字串替換為 `[REDACTED]`，金鑰僅存後端 `.env`。 |
| 試穿外套時連帶移除原本的牛仔褲。 | Prompt 由列舉保留配件改為未編輯衣物部位保持不變（V3）。 |

本系統在架構上採本機 SQLite 與靜態檔儲存，省去帳號驗證與雲端維護成本，同時避免公開部署導致 API 金鑰遭外部濫用。生圖解析度固定為 1K，在網頁辨識度、生成速度與呼叫成本之間取得平衡。已知限制包括外套內搭 T 恤容易消失、目前僅測試單一虛構人物與正面站姿，且尚未驗證細小 Logo 還原度與跨類別替換（例如長褲改長裙）；後續可評估導入專用虛擬試穿（VTON）模型與個人數位衣櫥管理。

---

## 六、生成式 AI 輔助使用說明

開發階段使用的 AI 工具分工、品牌更名紀錄、展示素材來源及相關操作截圖，均已彙整於課程繳交版 PDF 附錄。
