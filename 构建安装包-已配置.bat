@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12"
set "VOLTIX_PYTHON=%PY%\python.exe"
set "PATH=D:\software\KAIFA\NSIS;%PATH%"
set "PYTHONPATH=D:\software\KAIFA\_runtime_config;D:\software\KAIFA\PySide6-Essentials;D:\software\KAIFA\winrt-runtime;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth.GenericAttributeProfile;D:\software\KAIFA\winrt-Windows.Devices.Enumeration;D:\software\KAIFA\winrt-Windows.Storage.Streams;D:\software\KAIFA\winrt-Windows.Foundation;D:\software\KAIFA\winrt-Windows.Foundation.Collections;D:\software\KAIFA\hidapi;D:\software\KAIFA\PyInstaller"
powershell -NoProfile -ExecutionPolicy Bypass -File "installer\build_installer.ps1"
pause
