@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "stage2-work.sqlite3" (
    copy /b "results\stage2.sqlite3" "stage2-work.sqlite3" >nul || (
        echo Unable to create a working copy of the saved studies.
        pause
        exit /b 1
    )
)
python -m eidos --db stage2-work.sqlite3 serve --port 8766 --open
if errorlevel 1 pause
