@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist "%~dp0.python\pythonw.exe" (
    start "" "%~dp0.python\pythonw.exe" "%~dp0run.pyw"
    exit /b
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0run.pyw"
    exit /b
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" py -3w "%~dp0run.pyw"
    exit /b
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" python "%~dp0run.pyw"
    exit /b
)

echo 未找到 Python，请先安装 Python 3.10+ 并勾选 "Add to PATH"。
pause
