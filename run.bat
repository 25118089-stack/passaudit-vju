@echo off
setlocal
cd /d "%~dp0"
if not defined PORT set "PORT=8000"

where npm >nul 2>nul
if errorlevel 1 (
    if not exist "frontend\dist\index.html" (
        echo Node.js/npm is required to build the frontend. Install Node.js 20+ or provide frontend\dist first.
        exit /b 1
    )
) else (
    if not exist "frontend\node_modules\vite\bin\vite.js" (
        call npm --prefix frontend install --no-audit --no-fund
        if errorlevel 1 exit /b 1
    )
    call npm --prefix frontend run build
    if errorlevel 1 exit /b 1
)

start "" "http://127.0.0.1:%PORT%/"
python -m uvicorn api.main:app --host 127.0.0.1 --port %PORT%
if errorlevel 1 pause
