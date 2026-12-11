@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12"
set "PYTHONPATH=D:\software\KAIFA\_runtime_config;D:\software\KAIFA\PySide6-Essentials;D:\software\KAIFA\winrt-runtime;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth.GenericAttributeProfile;D:\software\KAIFA\winrt-Windows.Devices.Enumeration;D:\software\KAIFA\winrt-Windows.Storage.Streams;D:\software\KAIFA\winrt-Windows.Foundation;D:\software\KAIFA\winrt-Windows.Foundation.Collections;D:\software\KAIFA\hidapi;D:\software\KAIFA\PyInstaller"
"%PY%\python.exe" -m PyInstaller --noconfirm --clean --windowed --onedir --name Voltix ^
  --icon "assets\voltix.ico" ^
  --collect-all winrt ^
  --hidden-import hid ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  --exclude-module PySide6.Qt3DCore ^
  --exclude-module PySide6.QtWebEngineCore ^
  run.pyw
pause
