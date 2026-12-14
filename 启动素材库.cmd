@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
  py -3 -X utf8 bootstrap.py
) else (
  python -X utf8 bootstrap.py
)
if errorlevel 1 pause
endlocal
