@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo   打包 Voltix 为免安装 EXE
echo ========================================
echo.

python -m pip install pyinstaller
echo.
echo 开始打包（约 1~3 分钟）...
python -m PyInstaller --noconfirm --clean --windowed --onedir --name Voltix ^
  --icon "assets\voltix.ico" ^
  --collect-all winrt ^
  --hidden-import hid ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  --exclude-module PySide6.Qt3DCore ^
  --exclude-module PySide6.QtWebEngineCore ^
  run.pyw

echo.
if exist "dist\Voltix\Voltix.exe" (
    echo 打包完成：dist\Voltix\Voltix.exe
    echo 可以把整个 dist\Voltix 文件夹复制到任意位置，双击 Voltix.exe 运行。
) else (
    echo 打包失败，请查看上面的日志。
)
pause
