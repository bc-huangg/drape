# DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統

> **Virtual Fitting Studio｜先試穿，再決定。**  
> 國立暨南國際大學 1151《生成式AI：文字與圖像生成的原理與實務》期末專案
>
> **[觀看 3 分鐘 Demo 介紹影片（YouTube）](https://youtu.be/ZUz6ev5_oPI)** · [查看期末報告摘要](docs/report-draft.md)

![DRAPE 虛擬試穿操作介面](design/screenshots/after/tryon-result-1440.jpg)

## 核心功能

| 功能 | 說明 | 模型 |
| --- | --- | --- |
| **虛擬試穿** | 拖曳或 `Ctrl+V` 貼上人物照與服裝照，內建 V1/V2/V3 提示詞版本與 Before/After 滑桿對照 | `seedream-5-0-flash`（APIMart） |
| **一鍵風格改造** | 8 種預設風格（日系休閒、韓系簡約、美式街頭、老錢風、商務正式、戶外機能、極簡質感、復古 Y2K）與自然語言自訂 | `seedream-5-0-flash`（APIMart） |
| **穿搭分析** | 透過 JSON Schema 與 Pydantic 驗證，穩定輸出風格定位、配色、適合場合、優點、改善建議與配件搭配 | `gemini-4-hydrogen`（Google Gemini） |
| **穿搭對決** | 一次輸入 2–3 套穿搭照與指定場合，輸出評分、優缺點比較、推薦結論與 AI 主觀建議聲明 | `gemini-4-hydrogen`（Google Gemini） |
| **AI Generation Lab** | 自動將每次 Prompt、模型參數、耗時與反思備註存入本機 SQLite，支援 2–3 筆並排比較與匯出 Markdown／JSON | 本機 SQLite |

## 實測展示

### Prompt Engineering：V1 / V2 / V3 虛擬試穿對照

同一張人物照與卡其色雙排扣風衣商品圖，僅調整 Prompt：V1／V2 未涵蓋所有非替換衣物，導致原本的牛仔褲被移除；V3 改為涵蓋式約束（`unedited clothing parts from Image 1 untouched`）後，成功只替換外套並完整保留牛仔褲與白鞋。

| 原始人物照 | 衣物商品圖 | V1 基礎版（10.8s） | V2 人物一致性（10.8s） | V3 精細控制（13.3s） |
| :---: | :---: | :---: | :---: | :---: |
| ![人物](docs/images/exp-person.jpg) | ![風衣](docs/images/exp-garment-trench.jpg) | ![V1](docs/images/exp-v1.jpg) | ![V2](docs/images/exp-v2.jpg) | ![V3](docs/images/exp-v3.jpg) |

![AI Generation Lab 並排對照](design/screenshots/after/lab-compare-1440.jpg)

### 一鍵風格改造實測（同一人物）

| 老錢風（8.6s） | 極簡質感（8.4s） | 韓系簡約（11.4s） | 美式街頭（11.2s） |
| :---: | :---: | :---: | :---: |
| ![老錢風](docs/images/style-old-money.jpg) | ![極簡質感](docs/images/style-minimal-luxury.jpg) | ![韓系簡約](docs/images/style-korean-minimal.jpg) | ![美式街頭](docs/images/style-american-street.jpg) |

### 穿搭對決 Outfit Battle（約會場合）

![穿搭對決結果](design/screenshots/after/battle-result-1440.jpg)

> 所有試穿與風格畫面皆為 AI 視覺模擬，不保證實際尺寸與合身度；穿搭評分與建議皆附主觀聲明，僅供參考。實驗用人物與商品圖皆為虛構生成素材。

## 系統架構

```mermaid
flowchart LR
    U["使用者瀏覽器<br/>React + TypeScript + Tailwind"] -->|HTTP / FormData| F["FastAPI 後端<br/>127.0.0.1:8000"]
    F -->|雙圖試穿 / 風格改造| G1["APIMart<br/>seedream-5-0-flash"]
    F -->|Structured Output 分析 / 對決| G2["Google Gemini API<br/>gemini-4-hydrogen"]
    F -.->|備援（.env 切換）| G3["kie.ai<br/>nano-banana-3 / gemini-4-hydrogen-openai"]
    F -->|實驗紀錄| DB[("SQLite WAL<br/>stylesync.db")]
    F -->|靜態圖片與快取| FS["uploads / outputs"]
```

## 技術亮點

- **可切換多供應商 Provider 層**：透過 `backend/.env` 在 APIMart、kie.ai 與 Google Gemini 之間切換生圖或分析模型，不更動前端與資料庫。
- **結構化輸出雙重保護**：呼叫端指定 JSON Schema，回傳後以 Pydantic 驗證欄位；失敗紀錄自動寫入實驗室而非回傳破損資料。
- **影像前處理與安全防護**：Pillow 自動修正手機照片 EXIF 轉向並等比壓縮；對外錯誤訊息自動將金鑰遮蔽為 `[REDACTED]`；API 金鑰僅留存後端本機 `.env`。
- **高效能本機體驗**：SQLite WAL 模式與查詢索引、共用 HTTP 連線池、自適應輪詢（`0.5s → 0.8s → 1.2s`）、GZip 回應壓縮與靜態圖片不可變快取。

## 快速安裝與啟動（Windows）

### 1. 設定 API 金鑰（僅存於本機後端，不進版控）

1. 複製 `backend\.env.example` 為 `backend\.env`。
2. 填入 `APIMART_API_KEY=...`（生圖：試穿與風格改造，預設 `seedream-5-0-flash`）。
3. 填入 `GEMINI_API_KEY=...`（穿搭分析與對決，預設 `gemini-4-hydrogen`）。
4. （選填備援）`KIE_API_KEY`：將 `STYLESYNC_IMAGE_PROVIDER` 或 `STYLESYNC_TEXT_PROVIDER` 設為 `kie` 即可切換。

> 本專案刻意不公開部署線上網站，避免個人 API 金鑰遭外部濫用。

### 2. 一鍵啟動

```bat
start.bat
```

- 前端介面：`http://localhost:5173`
- 後端 API 文件：`http://127.0.0.1:8000/docs`

### 3. 手動啟動與測試

```powershell
# 後端
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 後端單元測試
.\.venv\Scripts\pytest.exe -v

# 前端（另一視窗）
cd frontend
npm install
npm run dev
```

### 4. V1 / V2 / V3 試穿對照批次腳本

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_tryon.py --person "C:\path\to\person.jpg" --garment "C:\path\to\garment.jpg"
```

## 目錄結構

- `backend/app/`：FastAPI 路由、多 Provider AI 串接、V1–V3 提示詞引擎、SQLite 與圖片處理。
- `backend/scripts/verify_tryon.py`：V1 / V2 / V3 批次驗證工具。
- `backend/tests/`：後端 API 與 Provider 單元測試（`pytest`）。
- `frontend/`：Vite + React + TypeScript + Tailwind 實作之 DRAPE 五大工作區介面。
- `docs/report-draft.md`：期末報告摘要（完整繳交版 PDF 含課程規定之 AI 使用揭露附錄，不入公開版控）。
- `docs/images/`：報告與 README 引用之實測對照圖片。
- `design/screenshots/`：各工作區操作介面實拍截圖與改版演進紀錄。
