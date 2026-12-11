@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo   Voltix 依赖安装
echo ========================================
echo.

python -m pip install --upgrade pip
echo.
echo [1/3] 安装界面框架 PySide6 ...
python -m pip install PySide6-Essentials
echo.
echo [2/3] 安装蓝牙读取组件 (WinRT) ...
python -m pip install winrt-runtime winrt-Windows.Devices.Bluetooth winrt-Windows.Devices.Bluetooth.GenericAttributeProfile winrt-Windows.Devices.Enumeration winrt-Windows.Storage.Streams winrt-Windows.Foundation winrt-Windows.Foundation.Collections
echo.
echo [3/3] 安装罗技 HID 支持 (可选) ...
python -m pip install hidapi
echo.
echo 安装结束。双击 "启动 Voltix.bat" 即可运行。
pause
