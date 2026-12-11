@echo off
chcp 65001 >nul
set "PY=C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12"
set "PYTHONPATH=D:\software\KAIFA\_runtime_config;D:\software\KAIFA\PySide6-Essentials;D:\software\KAIFA\winrt-runtime;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth.GenericAttributeProfile;D:\software\KAIFA\winrt-Windows.Devices.Enumeration;D:\software\KAIFA\winrt-Windows.Storage.Streams;D:\software\KAIFA\winrt-Windows.Foundation;D:\software\KAIFA\winrt-Windows.Foundation.Collections;D:\software\KAIFA\hidapi;D:\software\KAIFA\PyInstaller"
if not exist "%PY%\pythonw.exe" (
    echo 未找到 Python 3.13: %PY%\pythonw.exe
    pause
    exit /b 1
)
start "" "%PY%\pythonw.exe" "%~dp0run.pyw"
