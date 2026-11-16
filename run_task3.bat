@echo off
setlocal
cd /d "%~dp0"
if not exist "data\domain_indexes\medquad\manifest.json" (
    echo ERROR: MedQuAD index is missing.
    echo Build it first with: .venv\Scripts\python.exe scripts\build_medquad_index.py
    exit /b 1
)
echo Task 3: Medical Q^&A chatbot
call zzrun.bat
endlocal
