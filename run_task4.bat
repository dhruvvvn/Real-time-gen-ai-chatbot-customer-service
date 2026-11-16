@echo off
setlocal
cd /d "%~dp0"
if not exist "data\domain_indexes\arxiv_cs\manifest.json" (
    echo ERROR: arXiv index is missing.
    echo Prepare it with: .venv\Scripts\python.exe scripts\prepare_arxiv_subset.py
    echo Then build it with: .venv\Scripts\python.exe scripts\build_arxiv_index.py
    exit /b 1
)
echo Task 4: arXiv Computer Science expert
call zzrun.bat
endlocal
