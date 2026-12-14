@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
set "entry=bootstrap.py"
if /i "%~1"=="--shortcut-only" set "entry=desktop.py"
py.exe -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
  py.exe -3 -X utf8 "%entry%"
  goto result
)
python.exe -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
  python.exe -X utf8 "%entry%"
  goto result
)
echo 请先安装 Python（程序运行环境）3.11 或更高版本。
goto failed
:result
if not errorlevel 1 exit /b 0
:failed
if /i not "%~1"=="--shortcut-only" pause
exit /b 1
