@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==================================================
echo   DRAPE — Windows 一鍵啟動腳本
echo ==================================================

if not exist "backend\.env" (
    echo [提醒] 尚未建立 backend\.env，將先複製範本...
    copy "backend\.env.example" "backend\.env" >nul
    echo [請注意] 請開啟 backend\.env 填入您的 KIE_API_KEY（或備援 GEMINI_API_KEY）後再重新執行，或直接啟動預覽介面。
)

echo [1/2] 啟動 FastAPI 後端 (http://127.0.0.1:8000)...
start "DRAPE Backend" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000"

echo [2/2] 啟動 Vite 前端 (http://localhost:5173)...
if not exist "frontend\node_modules" (
    echo 首次啟動，正在安裝前端相依套件...
    cd /d "%~dp0frontend" && call npm install
)
start "DRAPE Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo 啟動完成！請稍候數秒後開啟瀏覽器前往：http://localhost:5173
echo API 文件：http://127.0.0.1:8000/docs
pause
