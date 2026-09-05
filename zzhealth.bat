@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"
set /a FAIL=0
if not defined HF_HUB_OFFLINE set "HF_HUB_OFFLINE=1"

echo ========================================
echo GenAI Chatbot health check
echo ========================================
echo Project: %ROOT%
echo.

echo [1/5] Python environment and compilation
if not exist "%PY%" (
    echo FAIL: Python executable not found: %PY%
    set /a FAIL+=1
) else (
    "%PY%" -m compileall -q src api scripts ui
    if errorlevel 1 (
        echo FAIL: Python compilation failed. Review the syntax error above.
        set /a FAIL+=1
    ) else (
        echo PASS: Python compilation
    )
)
echo.

echo [2/5] Ollama and required models
powershell -NoProfile -Command "try { $tags=Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3; $names=@($tags.models | ForEach-Object { $_.name }); if (-not (($names -match '^mistral(:|$)') -and ($names -match '^llava(:|$)'))) { Write-Host ('FAIL: Required models missing. Found: ' + ($names -join ', ')); exit 1 }; Write-Host ('PASS: Ollama models: ' + ($names -join ', ')); exit 0 } catch { Write-Host ('FAIL: Ollama unavailable: ' + $_.Exception.Message); exit 1 }"
if errorlevel 1 set /a FAIL+=1
echo.

echo [3/5] API health and PostgreSQL
powershell -NoProfile -Command "try { $h=Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 5; if ($h.database -ne 'connected') { Write-Host ('FAIL: PostgreSQL is ' + $h.database); exit 1 }; if ($h.status -ne 'ok') { Write-Host ('FAIL: API status is ' + $h.status); exit 1 }; Write-Host ('PASS: API, PostgreSQL, FAISS vectors=' + $h.faiss_vectors); exit 0 } catch { Write-Host ('FAIL: API unavailable: ' + $_.Exception.Message); exit 1 }"
if errorlevel 1 set /a FAIL+=1
echo.

echo [4/5] Task 1 incremental verification
"%PY%" scripts\demo_task1_incremental.py 1
if errorlevel 1 (
    echo FAIL: Task 1 verification failed. Review the traceback above.
    set /a FAIL+=1
) else (
    echo PASS: Task 1 incremental verification
)
echo.

echo [5/5] Task 2 multimodal verification
"%PY%" scripts\demo_task2.py
if errorlevel 1 (
    echo FAIL: Task 2 verification failed. Review the traceback above.
    set /a FAIL+=1
) else (
    echo PASS: Task 2 multimodal verification
)
echo.

echo ========================================
if "%FAIL%"=="0" (
    echo ALL CHECKS PASSED
    endlocal & exit /b 0
) else (
    echo %FAIL% CHECKS FAILED
    echo The failing section above gives the exact cause.
    endlocal & exit /b 1
)
