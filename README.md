# DRAPE｜基於生成式 AI 的虛擬試穿與個人化穿搭推薦系統

> Virtual Fitting Studio｜先試穿，再決定。  
> 國立暨南國際大學 1151《生成式AI：文字與圖像生成的原理與實務》期末專案
>
> [Demo 介紹影片（YouTube）](https://youtu.be/ZUz6ev5_oPI) · [期末報告摘要](docs/report-draft.md)

![DRAPE 虛擬試穿操作介面](design/screenshots/after/tryon-result-1440.jpg)

## 核心功能

- 虛擬試穿：支援拖曳與剪貼簿貼圖，提供 V1 至 V3 Prompt 版本與 Before/After 滑桿對照。
- 風格改造：內建 8 種預設風格與自然語言微調，由 `seedream-5-0-flash` 生成。
- 穿搭分析：透過 `gemini-4-hydrogen` 與 JSON Schema 輸出結構化建議，並以 Pydantic 驗證。
- 穿搭對決：同時比較 2 至 3 套穿搭與指定場合，產生評分、推薦理由與主觀提醒。
- 實驗室紀錄：自動將 Prompt、模型參數、耗時與反思備註存入本機 SQLite，支援並排比較與匯出。

## 快速啟動（Windows）

1. 將 `backend\.env.example` 複製為 `backend\.env`，填入 `APIMART_API_KEY` 與 `GEMINI_API_KEY`。
2. 執行 `start.bat` 啟動前後端服務。
3. 開啟 `http://localhost:5173`（API 文件位於 `http://127.0.0.1:8000/docs`）。

> 本專案採本機執行，未公開部署線上網站，以避免 API 金鑰遭外部濫用。

## 目錄索引

- `backend/`：FastAPI 後端、多供應商模型介面、Prompt 模板與 SQLite 儲存。
- `frontend/`：Vite、React、TypeScript 與 Tailwind 前端介面。
- `docs/report-draft.md`：期末報告摘要、實驗數據與 Prompt 對照說明。
- `docs/images/`：報告引用之風衣實驗與風格改造實測圖片。
- `design/screenshots/`：各功能頁面操作截圖。
