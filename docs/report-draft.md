# DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統

> **Demo 介紹影片（3 分鐘內 YouTube 連結）**：https://youtu.be/ZUz6ev5_oPI  
> **專案原始碼**：https://github.com/bc-huangg/drape  
> **課程**：1151-T05006 生成式AI：文字與圖像生成的原理與實務  
> **學生**：黃邦宸

---

## 一、專案目的與和一般 AI 工具的差異

網路買衣服時，我常遇到三個困擾：看不到穿在自己身上的樣子、想嘗試新風格卻不知從哪搭起，以及約會或面試前在兩三套候選穿搭之間猶豫不決。所以我以「先試穿，再決定。」為核心，做了 **DRAPE**——把多模態圖像生成、結構化視覺分析與實驗紀錄整合進同一個本機 Web App。

| 比較面向 | 一般生圖工具／聊天介面 | DRAPE 虛擬試穿工作台 |
| --- | --- | --- |
| 試穿操作流程 | 每次重貼兩張圖、手打長篇約束提示詞 | 拖曳或 `Ctrl+V` 貼圖，內建 V1/V2/V3 模板與 Before/After 滑桿直接比較 |
| 穿搭分析輸出 | 自由段落，格式隨模型發揮浮動 | 指定 JSON Schema 並以 Pydantic 驗證，穩定呈現配色、場合、優缺點與配件建議 |
| 多套穿搭比較 | 難以並排檢視評分與決策依據 | 一次輸入 2–3 套穿搭＋指定場合，輸出結構化評分、推薦理由與主觀聲明 |
| 實驗可重現性 | 對話洗掉就找不到當時的 Prompt 與參數 | 內建 AI Generation Lab 自動保存每筆輸入圖、完整 Prompt、耗時與反思備註 |

---

## 二、使用的生成式 AI 模型與技術選型

| 任務模組 | 採用模型 | 呼叫方式 | 選用原因與實測耗時 |
| --- | --- | --- | --- |
| AI 虛擬試穿 | `seedream-5-0-flash`（APIMart） | 非同步圖像生成 API＋自適應輪詢，1K 解析度 | 支援人物＋衣物雙圖參考，實測單次 10.8–13.3 秒；可透過 `.env` 切換 `kie.ai` 或 Google Gemini 備援 |
| AI 一鍵風格改造 | `seedream-5-0-flash`（APIMart） | 單張人物參考圖＋8 種預設風格／自然語言指令 | 與試穿共用提示詞引擎與連線管理，實測單次 8.4–11.4 秒 |
| AI 穿搭分析 | `gemini-4-hydrogen`（Google Gemini 直連） | `google-genai` SDK，`application/json`＋Schema，回傳後 Pydantic 驗證 | 視覺理解穩定且原生支援結構化輸出，實測單次約 13.9 秒 |
| AI 穿搭對決 Outfit Battle | `gemini-4-hydrogen`（Google Gemini 直連） | 一次輸入 2–3 張穿搭圖＋指定場合，結構化 JSON 評析 | 可同時比較多套穿搭並附上主觀聲明，實測 3 套對決約 19.2 秒 |

**供應商切換歷程**：初期 Google AI Studio 免費方案的生圖額度為 0（HTTP 429），改接 `kie.ai`（`nano-banana-3` 生圖＋`gemini-4-hydrogen-openai` 分析）；後續錄製 Demo 時用完 `kie.ai` 免費方案的檔案上傳額度（30 檔／30 天），最終切換為 **APIMart 生圖＋Google Gemini 直連分析**，保留三家供應商可由 `backend/.env` 切換。目前資料庫中的 12 筆紀錄皆為最終架構重新產生。

---

## 三、開發重點與 Prompt 調整過程

### 3.1 三版虛擬試穿 Prompt 關鍵指令差異

完整英文 Prompt 位於 `backend/app/prompts.py` 與 Generation Lab 紀錄，以下摘錄影響結果最關鍵的約束差異：

| 版本 | 關鍵英文指令摘錄 | 設計意圖 |
| --- | --- | --- |
| V1 基礎版 | `Please dress the person in Image 1 with the clothing from Image 2 and generate a realistic photo.` | 基準對照組，測試模型預設行為 |
| V2 人物一致性版 | `Strictly preserve the person's exact face, ... pose from Image 1.`<br>`Keep ... non-replaced items (such as shoes, bags, or accessories ...) unchanged.` | 鎖定臉部、髮型、姿勢、背景與部分配件 |
| V3 精細控制版 | `Faithfully retain the garment's exact silhouette, neckline, sleeve length, cut, color shade, fabric texture ...`<br>`Keep the entire background, floor, framing, and unedited clothing parts from Image 1 untouched.` | 強化衣物細節、自然垂墜與遮擋關係，並改用涵蓋式約束保住「未編輯衣物」 |

### 3.2 風衣試穿對照實測

同一位人物（白 T 恤＋淺藍直筒牛仔褲＋白球鞋）、同一張卡其色雙排扣風衣商品圖，模型 `seedream-5-0-flash`、1K 解析度，僅改變 Prompt：

| 原始人物照 | 衣物商品圖 | V1 基礎版 | V2 人物一致性版 | V3 精細控制版 |
| --- | --- | --- | --- | --- |
| ![人物](images/exp-person.jpg) | ![風衣](images/exp-garment-trench.jpg) | ![V1](images/exp-v1.jpg) | ![V2](images/exp-v2.jpg) | ![V3](images/exp-v3.jpg) |

| 比較面向 | V1 基礎版 | V2 人物一致性版 | V3 精細控制版 |
| --- | --- | --- | --- |
| 人物一致性 | 臉、髮型、站姿大致保留 | 臉、髮型、站姿保留良好 | 臉、髮型、站姿保留良好 |
| 衣物與原穿搭保留 | 風衣細節還原；但牛仔褲被移除，下半身變光腿 | 風衣還原同 V1；牛仔褲仍被移除 | 風衣細節還原，牛仔褲與白鞋完整保留 |
| 背景與光影 | 背景、地面陰影與原圖一致 | 同左 | 同左；風衣下擺與牛仔褲銜接自然 |
| 生成耗時 | 10,780 ms（成功） | 10,810 ms（成功） | 13,342 ms（成功，多約 2.5 秒） |

### 3.3 觀察結論與 V3 泛化測試

1. 模型本身的人物與背景保留已算穩定，三版真正拉開差距的是「其他衣物會不會被連帶換掉」。
2. V2 雖列舉保留鞋子、包包、配件，卻漏寫褲子，牛仔褲依然消失；V3 改成「未被編輯的衣物部位保持不變」這種涵蓋式描述後，牛仔褲才成功留住。
3. 三版都出現同一個問題：原本的白 T 恤內搭不見，風衣領口直接露出皮膚。目前約束只保住了下半身，下一版（V4）需要再補「內搭與外套的層次關係」。
4. **泛化驗證**：改用 V3 試穿黑色皮夾克與酒紅色麻花針織衫，兩次都保住牛仔褲與白鞋，皮革光澤與麻花紋路清楚還原。

| V3＋黑色皮夾克（11.9 秒） | V3＋酒紅麻花針織衫（12.0 秒） |
| --- | --- |
| ![V3 皮夾克](images/exp-v3-leather.jpg) | ![V3 針織衫](images/exp-v3-knit.jpg) |

![Generation Lab 並排對照](../design/screenshots/after/lab-compare-1440.jpg)

---

## 四、專案最終成果與操作畫面

### 4.1 虛擬試穿（Before / After 滑桿比較）
![虛擬試穿](../design/screenshots/after/tryon-result-1440.jpg)

### 4.2 一鍵風格改造（8 種預設風格＋自然語言自訂）
![風格改造介面](../design/screenshots/after/studio-result-1440.jpg)

| 老錢風（8.6 秒） | 極簡質感（8.4 秒） | 韓系簡約（11.4 秒） | 美式街頭（11.2 秒） |
| --- | --- | --- | --- |
| ![老錢風](images/style-old-money.jpg) | ![極簡質感](images/style-minimal-luxury.jpg) | ![韓系簡約](images/style-korean-minimal.jpg) | ![美式街頭](images/style-american-street.jpg) |

### 4.3 穿搭分析（Structured Output 結構化輸出）
![穿搭分析](../design/screenshots/after/tryon-analysis-1440.jpg)

實測紀錄摘要（`gemini-4-hydrogen`，13.9 秒）：判斷皮衣丹寧造型為「率性俐落的都會街頭風」，指出黑皮衣與淺藍丹寧的深淺對比、短版高腰比例與微 V 領拉長效果，並提出「補上合身內搭」與「加銀扣皮帶」兩項具體建議，底部附上 AI 主觀評估提醒。

### 4.4 穿搭對決 Outfit Battle（約會場合 3 套實測）
![穿搭對決](../design/screenshots/after/battle-result-1440.jpg)

| 編號 | 造型名稱 | 場合契合 | 整體協調 | 評語重點 |
| --- | --- | --- | --- | --- |
| #1 | 灰階極簡俐落西裝褲裝 | 7 / 10 | 9 / 10 | 同色系質感佳，但偏向職場，約會稍有距離感 |
| #2 | 個性黑皮衣率性丹寧裝 | 8 / 10 | 8 / 10 | 比例俐落酷帥，單穿層次與柔和感略低 |
| **#3（推薦）** | **酒紅麻花針織休閒丹寧裝** | **9 / 10** | **8 / 10** | **色調柔和襯膚色、親和力高，建議前擺微紮拉高腰線** |

### 4.5 AI Generation Lab 與紀錄總覽
![Generation Lab](../design/screenshots/after/lab-1440.jpg)
![Gallery](../design/screenshots/after/gallery-1440.jpg)

---

## 五、開發問題、設計取捨與已知限制

| 問題 | 解法 |
| --- | --- |
| Google 免費生圖額度為 0，`kie.ai` 上傳額度用完 | 抽出 Provider 層，生圖與文字模型可透過 `.env` 切換供應商，不必改前端或資料庫 |
| 手機照片 EXIF 方向錯誤與大圖上傳緩慢 | 上傳時統一以 Pillow 修正 EXIF 轉向，等比縮小過大圖片後再存檔與送出 |
| 非同步生圖輪詢太慢或請求過於頻繁 | 輪詢間隔自 0.5 秒逐步拉長至 1.2 秒並設總等待上限，逾時回傳明確錯誤 |
| 模型偶爾回傳缺欄位或無效 JSON | 帶 JSON Schema 要求結構化輸出，回傳後再用 Pydantic 驗證；失敗則寫入實驗室錯誤紀錄 |
| 錯誤訊息可能夾帶 API 金鑰 | 對外回傳前將金鑰替換為 `[REDACTED]`；金鑰僅留後端 `.env`，不進前端與版控 |
| 試穿外套時連牛仔褲一起被換掉 | Prompt 由「列舉保留物件」改寫為「未編輯衣物部位保持不變」（V3） |

**設計取捨與已知限制**：本機採用 SQLite 與靜態檔儲存，省去雲端登入與部署成本，也避免公開部署燒毀 API 額度；生圖固定 1K 解析度，在清晰度、速度與費用間取得平衡。目前仍有幾項限制：外套內搭 T 恤容易消失、實驗樣本目前僅涵蓋單一正面站姿人物、細小文字／Logo 還原與跨類別替換（如褲改長裙）尚未測試。未來可進一步評估專用虛擬試穿（VTON）模型與個人數位衣櫥管理。

---

## 六、生成式 AI 輔助使用揭露

本專案開發階段使用的 AI 工具分工、品牌更名紀錄與展示素材（虛構人物商品圖、旁白與配樂）皆已整理為完整揭露附錄，隨課程繳交版 PDF 一併提交。
