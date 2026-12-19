# DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統

> Virtual Fitting Studio｜先試穿，再決定。  
> 國立暨南國際大學 1151《生成式AI：文字與圖像生成的原理與實務》期末專案
>
> Demo 影片：https://youtu.be/ZUz6ev5_oPI

## 系統架構

```mermaid
flowchart LR
    U[使用者瀏覽器<br/>React + TypeScript + Tailwind] -->|HTTP / FormData| F[FastAPI 後端<br/>127.0.0.1:8000]
    F -->|多圖參考試穿 / 風格改造| G1[APIMart<br/>seedream-5-0-flash]
    F -->|Structured Output 分析 / 對決| G2[Google Gemini API<br/>gemini-4-hydrogen]
    F -.->|備援（.env 切換）| G3[kie.ai<br/>nano-banana-3 / gemini-4-hydrogen-openai]
    F -->|讀寫實驗紀錄| DB[(SQLite<br/>stylesync.db)]
    F -->|讀寫圖片| FS[本機靜態檔<br/>uploads / outputs]
```

## 快速安裝與啟動（Windows）

### 1. 設定 API 金鑰（僅存於本機後端，不進版控）
1. 複製 `backend\.env.example` 為 `backend\.env`。
2. 填入 `APIMART_API_KEY=...`（生圖：試穿與風格改造，預設 `seedream-5-0-flash`）。
3. 填入 `GEMINI_API_KEY=...`（穿搭分析與對決，預設 `gemini-4-hydrogen`）。
4. （選填備援）`KIE_API_KEY`：將 `STYLESYNC_IMAGE_PROVIDER` 或 `STYLESYNC_TEXT_PROVIDER` 改成 `kie` 即可切換到 kie.ai。

### 2. 一鍵啟動
雙擊或於終端機執行：
```bat
start.bat
```
- 前端介面：`http://localhost:5173`
- 後端 API 文件：`http://127.0.0.1:8000/docs`

### 3. 手動啟動（除錯用）
```powershell
# 後端
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 前端（另一視窗）
cd frontend
npm install
npm run dev
```

## Prompt Engineering V1 / V2 / V3 真實可行性驗證腳本

填好 `backend/.env` 的生圖金鑰（預設 `APIMART_API_KEY`）後，可直接用同一組人物照與衣物照一鍵跑完三版對照實驗，並自動寫入 **AI Generation Lab**：

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\verify_tryon.py --person "C:\path\to\person.jpg" --garment "C:\path\to\garment.jpg"
```

## 目錄結構

- `backend/app/`：FastAPI 路由、多 Provider AI 串接（生圖 APIMart、分析 Gemini，kie.ai 備援）、V1–V3 提示詞引擎、SQLite 與圖片儲存。
- `backend/scripts/verify_tryon.py`：V1/V2/V3 真實試穿批次驗證工具。
- `backend/tests/`：後端自動化單元測試（`pytest`，含 API 與各 Provider 串接）。
- `frontend/`：Vite + React + TypeScript + Tailwind 實作之 DRAPE Fashion Editorial 五大工作區介面與型別化 `src/lib/api.ts`。
- `lovable.md`：交由 Claude Code 實作 Fashion Editorial 前端之完整規格。
- `docs/`：期末報告草稿（`report-draft.md`）、3 分鐘 Demo 腳本（`demo-script.md`）（AI 使用揭露紀錄併入期末報告 PDF 繳交）；報告引用的實驗圖放在 `docs/images/`。
- `demo/`：產品介紹影片存放處（影片檔不進版控，請看上方 YouTube 連結）。
