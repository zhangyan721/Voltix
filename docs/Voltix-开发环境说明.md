# Voltix 开发环境说明

> 面向开发 / 接手同学。本文说明如何在当前环境运行源码、重新打包、验证环境，以及需要注意的坑。
> 最后更新：2026-12-12 03:15 · 对应应用版本：1.1.2（含 VK 无线键鼠协议）

---

## 1. 先说结论

| 目的 | 直接用这个 | 状态 |
| --- | --- | --- |
| 源码运行 | `启动Voltix-已配置.bat` | 已就绪 |
| 打包免安装版 | `打包为EXE-已配置.bat` | 已就绪 |
| 构建安装包 | `构建安装包-已配置.bat` | 已就绪 |
| 只想使用程序 | `dist\Voltix-Setup-1.1.2.exe` | 已就绪，无需 Python；已重建含 VK 协议 |

**重要：不要运行 `安装依赖.bat`。** 它调用系统 `python`，会把依赖装到 WorkBuddy 自带的 Python 里，而不是本文约定的 `D:\Software\kaifa` 目录。所有源码操作请使用带“已配置”字样的 bat。

---

## 2. 环境要求

| 类别 | 要求 |
| --- | --- |
| 操作系统 | Windows 10 / 11（当前为 Windows 11 专业版 Insider Preview，build 26340 x64） |
| Python | 3.10+；当前环境按 3.13 配置（`C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12\python.exe`，实际版本 3.13.14） |
| 界面 | PySide6-Essentials 6.12.1 |
| 蓝牙电量 | winrt-runtime 4.2.1 + 5 个 `winrt-Windows.*` 投影包 4!10.0.28000.2957 |
| HID 电量 | hidapi 0.16.0，覆盖罗技 HID++、VK（瓦尔基里）以及雷蛇/雷柏/HyperX/VAXEE/Compx/英菲克协议 |
| 打包 | PyInstaller 6.22.3；生成安装包另需 NSIS 3.13 |
| 数据前提 | 蓝牙适配器 + 已配对外设、2.4G 接收器（VK 等）或笔记本电池；无设备时可开演示模式 |

---

## 3. 当前环境已就绪的内容

### 3.1 目录约定

依赖不装在 Python 的 `site-packages`，而是按“已配置”bat 硬编码的名称，分别放在 `D:\Software\kaifa\` 下，再通过 `PYTHONPATH` 串起来：

```text
D:\Software\kaifa\
├─ _runtime_config\                          公共配置（当前为空）
├─ PySide6-Essentials\                       PySide6 6.12.1 + shiboken6 6.12.1
├─ winrt-runtime\                            winrt-runtime 4.2.1 + typing_extensions 4.16.0
├─ winrt-Windows.Devices.Bluetooth\
├─ winrt-Windows.Devices.Bluetooth.GenericAttributeProfile\
├─ winrt-Windows.Devices.Enumeration\
├─ winrt-Windows.Storage.Streams\
├─ winrt-Windows.Foundation\
├─ winrt-Windows.Foundation.Collections\      以上均为 4!10.0.28000.2957
├─ hidapi\                                   hidapi 0.16.0
├─ PyInstaller\                              PyInstaller 6.22.3 及依赖
└─ NSIS\                                     NSIS 3.13，makensis.exe 在根目录
```

### 3.2 版本速查

注意：PATH 里找到的是 WorkBuddy 内置工具，和 kaifa 目录下安装的不是同一套。查版本时要指定绝对路径。

| 软件 | PATH 中版本 | `D:\Software\kaifa` 中版本 |
| --- | --- | --- |
| Python | 3.13.14（目录名是 3.13.12） | 3.15.2 |
| Git | 2.55.0.windows.3 | 2.56.1.windows.2 |
| Node.js | v22.23.4 | v22.14.0 |
| PySide6 | — | 6.12.1 |
| winrt-runtime | — | 4.2.1 |
| hidapi | — | 0.16.0 |
| PyInstaller | — | 6.22.3 |
| NSIS | — | 3.13 |

版本查询命令：

```bash
python -V
git --version
node -v
```

```powershell
& 'D:\Software\kaifa\Git\cmd\git.exe' --version
& 'D:\Software\kaifa\nodejs\node.exe' -v
& 'D:\Software\kaifa\NSIS\makensis.exe' /VERSION
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' |
  Where-Object { $_.DisplayName -like '*Voltix*' } |
  Select-Object DisplayName, DisplayVersion, InstallLocation
```

---

## 4. 快速开始

### 4.1 源码运行

直接双击项目根目录的 **`启动Voltix-已配置.bat`**。它内置了 Python 3.13 路径和完整的 `PYTHONPATH`，不依赖系统 PATH。

等价的手工命令（在 PowerShell 中，需先设置 PYTHONPATH，见第 7 节）：

```powershell
& 'C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12\pythonw.exe' 'E:\软件开发\IdeaWork\Voltix--github\run.pyw'
```

### 4.2 打包

```text
打包为EXE-已配置.bat      -> 免安装版，产物在 dist\Voltix\
构建安装包-已配置.bat      -> 带向导的安装包，产物在 dist\Voltix-Setup-<版本>.exe
```

两个 bat 都会自动设置 Python、依赖路径；构建安装包时还会把 `D:\software\KAIFA\NSIS` 加进 PATH。

### 4.3 只使用程序（不开发）

双击 `dist\Voltix-Setup-1.1.2.exe`，按向导安装即可，目标电脑无需 Python。该安装包已用当前源码重建（含 VK 协议），本机已覆盖安装到自定义目录 `D:\Software\其它\Voltix`，版本 1.1.2，开机启动项和卸载入口都在 HKCU。若 Windows 提示“已保护你的电脑”，选「更多信息 → 仍要运行」。

---

## 5. 换机器 / 重建环境的步骤

1. 安装 **Python 3.13**，并确保 pip 可用。
2. 在 `D:\Software\kaifa\` 下创建第 3.1 节列出的各个目录。
3. 对每个依赖执行（`<目录名>` 与 `<包名>` 见第 3.1 节）：

   ```bash
   python -m pip install --target "D:/Software/kaifa/<目录名>" <包名>
   ```

4. 安装 NSIS 到 `D:\Software\kaifa\NSIS`：

   ```powershell
   winget install --id NSIS.NSIS --version 3.13 `
     --location "D:\Software\kaifa\NSIS" `
     --accept-package-agreements --accept-source-agreements --silent
   ```

   > 本机直连 SourceForge / GitHub 下载 NSIS 会被 403 或空响应拦截，winget 可用。

5. 按第 7 节做一次验证，确认四个 provider 均 `available=true`。

---

## 6. 数据源与硬件前提

| 数据源 | 说明 | 本机状态 |
| --- | --- | --- |
| `bluetooth` | WinRT GATT 电池服务，需已配对的 BLE / 蓝牙外设 | 依赖就绪，但无蓝牙 PnP 设备，读不到真实数据 |
| `hidpp` | 罗技接收器 HID++ 2.0 | 依赖就绪，本机无罗技设备 |
| `vendor` | VK（瓦尔基里）2.4G 接收器，以及雷蛇/雷柏/HyperX/VAXEE/Compx/英菲克只读协议 | **已读到 2 台设备**：VK M5 PRO 鼠标 100%、VK 87 Max V2 键盘 73% |
| `system` | 笔记本内置电池 | 无 Battery 设备（台式机形态） |
| `demo` | 本地模拟数据 | 无设备时可在设置里开启演示模式看完整效果 |

`available=true` 只表示依赖就绪，不代表本机有可读取的设备；这是两回事。本机 `vendor` 依赖与设备均已就绪：两台 VK 键鼠走 2.4G 接收器（VID `374A`，厂商集合 `FFFF:0002`，feature report `0xF7`），不依赖蓝牙。

> **注意安装包版本**：2026-12-05 构建的旧 1.1.2 不含 VK 协议，会显示 `vendor` 0 台设备。本机已用当前源码重建安装包并覆盖安装，`dist\Voltix-Setup-1.1.2.exe` 与已安装目录都是新构建。若换机后仍读不到 VK 键鼠，先确认程序是不是新构建（跑 `--diag` 看 `vendor.devices`）。

**VK 键盘显示离线但电量有值**：键盘休眠时接收器回帧的在线标志为「未连接」，`connected=false`，但电量是接收器缓存值、仍有效；按一下键盘唤醒后应转为在线。这是 VK 协议的正常表现，不是读取失败。

---

## 7. 验证清单

### 7.1 依赖导入

设置好 PYTHONPATH 后执行：

```powershell
$env:PYTHONPATH = 'D:\software\KAIFA\_runtime_config;D:\software\KAIFA\PySide6-Essentials;D:\software\KAIFA\winrt-runtime;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth.GenericAttributeProfile;D:\software\KAIFA\winrt-Windows.Devices.Enumeration;D:\software\KAIFA\winrt-Windows.Storage.Streams;D:\software\KAIFA\winrt-Windows.Foundation;D:\software\KAIFA\winrt-Windows.Foundation.Collections;D:\software\KAIFA\hidapi;D:\software\KAIFA\PyInstaller'
$py = 'C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12\python.exe'
& $py -c "import PySide6, winrt, hid, PyInstaller; print('imports OK')"
```

预期输出：`imports OK`。

### 7.2 诊断模式

```powershell
& $py 'E:\软件开发\IdeaWork\Voltix--github\run.pyw' --diag "$env:TEMP\voltix_diag.json"
Get-Content "$env:TEMP\voltix_diag.json" -Raw | ConvertFrom-Json |
  Select-Object product, version, python, bluetooth_module, providers
```

当前环境预期：

```text
version: 1.1.2
python: 3.13.14
bluetooth_module.ok: true
providers: bluetooth=True, hidpp=True, vendor=True, system=True
vendor.devices: VK M5 PRO 100%（鼠标）、VK 87 Max V2 73%（键盘，休眠时 connected=false）
```

查看 VK 设备明细：

```powershell
$d = Get-Content "$env:TEMP\voltix_diag.json" -Raw | ConvertFrom-Json
$d.providers | Where-Object { $_.key -eq 'vendor' } |
  ForEach-Object { $_.devices | Select-Object name, kind, battery, connected }
```

若要确认接收器与报告格式，跑全量 HID 探测：

```powershell
& $py 'E:\软件开发\IdeaWork\Voltix--github\run.pyw' --hidscan "$env:TEMP\voltix_hid.json"
```

`vendor.protocols` 中应包含 `vk`；`vendor.candidates` 会列出 VID `374A` 的接收器集合。

### 7.3 打包工具

```powershell
& 'D:\Software\kaifa\NSIS\makensis.exe' /VERSION
```

预期输出：`v3.13`。

---

## 8. 常见问题

**Q：双击 `启动 Voltix.bat` 报 `ModuleNotFoundError: PySide6`？**
A：这个 bat 用的是系统 `python`，而依赖不装在那里。请用 `启动Voltix-已配置.bat`。

**Q：能不能直接跑 `安装依赖.bat`？**
A：不要。它会把包装进 WorkBuddy 的 Python，不会进入 `D:\Software\kaifa`。

**Q：直接运行 `installer\build_installer.ps1` 找不到 makensis？**
A：脚本先找 `C:\Program Files (x86)\NSIS\makensis.exe`，再查 PATH。从 `构建安装包-已配置.bat` 进入没问题；直接跑 ps1 请先执行：

```powershell
$env:PATH = "D:\Software\kaifa\NSIS;$env:PATH"
```

**Q：怎么确认 Voltix 是否已安装？**
A：不要只看默认目录 `%LOCALAPPDATA%\Programs\Voltix`。查卸载登记（`HKCU`）、开始菜单、运行中的进程路径。本机装在 `D:\Software\其它\Voltix`。

**Q：README / 文档里的版本号对不上怎么办？**
A：以程序实际输出为准（`Voltix.exe --version` 或 `--diag` 的 `version` 字段），当前为 **1.1.2**。README 的安装包名、CHANGELOG 条目已同步到 1.1.2；`docs/系统体检-问题与优化方向.md` 与 `docs/架构梳理-Voltix-v1.1.1.md` 是标注了版本的历史快照，正文里的旧版本号与旧结论保留原样，看更新的状态请读本文档。

**Q：界面里没有设备数据？**
A：本机无蓝牙适配器、无笔记本电池；无线键鼠请确认是已支持的 2.4G 协议（VK / 雷蛇 / 雷柏 / HyperX / VAXEE / Compx / 英菲克）。当前已读到两台 VK 设备；若仍为空，先跑 `--diag` 看 `vendor.devices`，再用 `--hidscan` 看接收器是否被枚举。完全无设备时可开演示模式看界面效果。

**Q：`--hidscan` 里 `vendor.claimed=0`，是不是没识别？**
A：不是。诊断模式只列候选设备、不执行电量读取，所以 `claimed` 为 0 是正常的；能否读到要看 `--diag` 的 `vendor.devices`。

**Q：跑 `--diag` 时 `vendor` 是 0 台设备？**
A：先确认程序构建日期。2026-12-05 的旧 1.1.2 安装包不含 VK 协议，`dist\Voltix-Setup-1.1.2.exe` 已重建并包含。换机或重装后若仍读不到，用新安装包重新安装。

---

## 9. 关键路径速查

```text
项目根目录        E:\软件开发\IdeaWork\Voltix--github
源码入口          E:\软件开发\IdeaWork\Voltix--github\run.pyw
源码启动          E:\软件开发\IdeaWork\Voltix--github\启动Voltix-已配置.bat
打包免安装        E:\软件开发\IdeaWork\Voltix--github\打包为EXE-已配置.bat
构建安装包        E:\软件开发\IdeaWork\Voltix--github\构建安装包-已配置.bat
诊断命令          pythonw run.pyw --diag <输出文件>
依赖根目录        D:\Software\kaifa
NSIS              D:\Software\kaifa\NSIS\makensis.exe
Python 3.13       C:\Users\m1570\.workbuddy\binaries\python\versions\3.13.12\python.exe
已安装应用        D:\Software\其它\Voltix\Voltix.exe
配置与历史        %APPDATA%\Voltix
安装包            E:\软件开发\IdeaWork\Voltix--github\dist\Voltix-Setup-1.1.2.exe
```

完整 `PYTHONPATH`（可直接复制）：

```text
D:\software\KAIFA\_runtime_config;D:\software\KAIFA\PySide6-Essentials;D:\software\KAIFA\winrt-runtime;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth;D:\software\KAIFA\winrt-Windows.Devices.Bluetooth.GenericAttributeProfile;D:\software\KAIFA\winrt-Windows.Devices.Enumeration;D:\software\KAIFA\winrt-Windows.Storage.Streams;D:\software\KAIFA\winrt-Windows.Foundation;D:\software\KAIFA\winrt-Windows.Foundation.Collections;D:\software\KAIFA\hidapi;D:\software\KAIFA\PyInstaller
```

---

## 10. 相关文档

- 环境变更原始记录：`docs/开发环境配置与变更记录-2026-12-12.md`
- 产品使用与排障：`docs/Voltix-说明文档.md`
- 项目说明：`README.md`
