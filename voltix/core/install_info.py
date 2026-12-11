"""安装信息：判断当前是不是安装版，并找到卸载入口。

安装包由 installer/Voltix.nsi 生成，会写入标准卸载键，所以这里只读注册表，
不猜路径、不依赖文件是否存在，绿色版运行时自然返回空。
"""

from __future__ import annotations

import os
import sys

UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Voltix"


def _value(name: str) -> str:
    try:
        import winreg
    except ImportError:
        return ""
    roots = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            roots.append((root, view))
    for root, view in roots:
        try:
            with winreg.OpenKey(root, UNINSTALL_KEY, 0, winreg.KEY_READ | view) as key:
                return str(winreg.QueryValueEx(key, name)[0])
        except OSError:
            continue
    return ""


def is_installed() -> bool:
    return bool(_value("UninstallString"))


def install_dir() -> str:
    path = _value("InstallLocation")
    if path:
        return path
    exe = sys.executable if getattr(sys, "frozen", False) else ""
    return os.path.dirname(exe) if exe else ""


def uninstall_command() -> str:
    """返回卸载程序路径（不含参数），没有则返回空串。"""
    raw = _value("UninstallString")
    if not raw:
        return ""
    raw = raw.strip()
    if raw.startswith('"'):
        end = raw.find('"', 1)
        return raw[1:end] if end > 0 else ""
    # 没加引号的路径：按 .exe 截断
    lower = raw.lower()
    pos = lower.find(".exe")
    return raw[: pos + 4] if pos > 0 else raw
