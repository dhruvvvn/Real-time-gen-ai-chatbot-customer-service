@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo ERROR: Missing .venv at %PY%
    exit /b 1
)

if not exist "%CD%\frontend\node_modules" (
    if exist "C:\Users\HP\Desktop\Book reccomendation sys\frontend-react\node_modules" (
        cmd /c mklink /J "%CD%\frontend\node_modules" "C:\Users\HP\Desktop\Book reccomendation sys\frontend-react\node_modules" >nul 2>&1
    )
)

call zzrun.bat
endlocal
