@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo ========================================
echo   Voltix 一键打包安装程序
echo ========================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "installer\build_installer.ps1"
echo.
pause
