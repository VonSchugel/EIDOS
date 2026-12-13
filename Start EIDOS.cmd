@echo off
setlocal
cd /d "%~dp0"
python -m eidos serve --open
if errorlevel 1 pause
