@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo ERROR: Missing .venv. Create it first with: py -3.12 -m venv .venv
    exit /b 1
)

set "HF_HUB_OFFLINE=1"
set "TRANSFORMERS_OFFLINE=1"
set "PYTHONPATH=%CD%\src;%CD%"

rem Stop any old local server processes holding our ports
for %%P in (8000 5173 8501 8502) do (
    for /f "tokens=5" %%I in ('netstat -ano ^| findstr /r /c:":%%P .*LISTENING"') do taskkill /PID %%I /F >nul 2>&1
)

where ollama >nul 2>&1
if errorlevel 1 (
    echo WARNING: Ollama is not installed. The app will fall back to extractive responses.
) else (
    powershell -NoProfile -Command "try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
    if errorlevel 1 start "Ollama" powershell.exe -NoExit -Command "ollama serve"
)

echo Starting FastAPI backend on http://127.0.0.1:8000 ...
start "GenAI API" powershell.exe -NoExit -Command "Set-Location -LiteralPath '%CD%'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:PYTHONPATH='%CD%\src;%CD%'; & '%PY%' -m uvicorn api.main:app --host 127.0.0.1 --port 8000"

for /l %%I in (1,1,45) do (
    powershell -NoProfile -Command "try { $s=(Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2).status; if ($s -in @('ok', 'degraded')) { exit 0 } else { exit 1 } } catch { exit 1 }"
    if not errorlevel 1 goto api_ready
    powershell -NoProfile -Command "Start-Sleep -Seconds 1"
)
echo ERROR: Backend did not pass /health check in time. Check the GenAI API terminal window.
exit /b 1

:api_ready
echo Starting React portal on http://127.0.0.1:5173 ...
start "GenAI React UI" powershell.exe -NoExit -Command "Set-Location -LiteralPath '%CD%\frontend'; if (-not (Test-Path 'node_modules')) { npm install }; npm run dev"
echo Ready. Open http://127.0.0.1:5173 in your browser.
endlocal & exit /b 0
