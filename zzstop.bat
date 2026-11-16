@echo off
for %%P in (8000 5173 8501 8502) do (
    for /f "tokens=5" %%I in ('netstat -ano ^| findstr /r /c:":%%P .*LISTENING"') do taskkill /PID %%I /F >nul 2>&1
)
echo GenAI API and UI stopped.
