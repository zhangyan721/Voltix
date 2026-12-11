# Voltix · 外设电量管家

Windows 11 系统托盘里的一块「外设电量仪表盘」：鼠标、键盘、耳机、手柄、音箱、笔记本电池，
一眼看清还剩多少电，低电量提前提醒。

界面用 PySide6 全自绘，无边框圆角浮层、渐变色环、24 小时电量趋势，深浅色自动跟随系统。

> 完整的使用与运维手册（含安装向导、设置项、排障、隐私说明、配置字段表）见
> **`docs\Voltix-说明文档-v1.1.docx`**，同目录下还有它的 Markdown 源稿 `docs\Voltix-说明文档.md`。

![主面板](assets/shot_light.png)

---

## 功能

**电量监控**

- 蓝牙外设电量：通过 WinRT GATT 电池服务（0x180F / 0x2A19）读取，覆盖蓝牙鼠标、键盘、耳机、手柄、触控笔等
- 罗技无线设备：HID++ 2.0 直读接收器（Unifying / Bolt / Lightspeed）下与蓝牙直连的设备电量，
  自动读出真实型号（如 `G502 X PLUS`）、充电状态；已适配 Lightspeed 接收器「短/长报告分离到两个 HID 集合」的坑
- 其它品牌无线鼠标：按品牌协议直读 2.4G 接收器电量，已适配
  **VK（瓦尔基里）/ 雷蛇 / 雷柏 / HyperX / VAXEE / Compx（Zaopin、Kysona 等）/ 英菲克** 七套协议，
  只发只读查询，不写配置、不改 DPI、不碰灯光
- 本机电池：笔记本内置电池也作为一张卡片，显示充电状态与剩余时间
- 多数据源去重合并：同一只鼠标同时走蓝牙和接收器时只显示一条，某个数据源失败不影响其它设备
- 离线设备处理：蓝牙超过 5 分钟读不到时不再把旧电量当实时值显示，卡片显示 `—`，
  旧值留在展开详情的「上次 xx%」；面板与托盘的统计只算在线设备，可一键隐藏离线设备

**界面**

- 无边框圆角面板，底部弹出动画，点击外部自动收起
- 顶部渐变总览卡：在线设备数、平均电量、最低电量、充电中数量（离线设备不计入）
- 分类筛选：全部 / 键鼠 / 音频 / 游戏 / 其它，带实时计数
- 设备卡片：类型图标、电量色环（带充电闪电）、来源与连接状态
- 点击卡片展开：24 小时趋势曲线（峰值 / 谷值）、连接方式、设备类型、最近更新时间、数据源
- 电源色语义：≥46% 绿色，21–45% 琥珀，≤20% 红色
- 深浅主题自动跟随 Windows，五套强调色（靛蓝 / 紫罗兰 / 海洋 / 日落 / 薄荷）
- 面板高度随设备数量自适应，列表滚动时上下边缘渐隐

**托盘**

- 动态图标：**图标+数字（默认）** / 电池 / 圆环 / 极简四种样式，颜色为所有设备中最低的那一档；
  「图标+数字」把百分比直接画在电池形徽标里，不用点开就知道剩多少电
- 悬浮提示：在线 / 总设备数与最低的 5 台在线设备电量，离线设备单独标注「未连接」；
  图标颜色同样只按在线设备的最低电量计算
- 右键菜单：打开面板、立即刷新、设置、开机自启、退出
- 单击 / 双击图标开关面板

**提醒与系统**

- 低电量 / 告急两级阈值，Windows 原生通知，按设备去抖不会反复弹窗
- 开机自启（写当前用户注册表 Run 项，无需管理员权限）
- 刷新间隔可调（10 秒 ~ 1 小时）
- 历史电量存本地 SQLite，可一键清空
- 单实例运行：重复启动会把已有面板叫出来
- 完全离线，不联网、不上传任何数据

---

## 快速开始

### 1. 安装依赖

双击 **`安装依赖.bat`**，或手动执行：

```bat
python -m pip install PySide6-Essentials
python -m pip install winrt-runtime winrt-Windows.Devices.Bluetooth ^
  winrt-Windows.Devices.Bluetooth.GenericAttributeProfile ^
  winrt-Windows.Devices.Enumeration winrt-Windows.Storage.Streams ^
  winrt-Windows.Foundation winrt-Windows.Foundation.Collections
python -m pip install hidapi
```

> 需要 Python 3.10+（开发环境为 3.13）。国内网络慢可以加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。

### 2. 安装（推荐）

双击 **`dist\Voltix-Setup-1.1.2.exe`**，按向导走完：

![安装向导](assets/setup_wizard.png)

1. 欢迎页 → 使用许可与隐私说明
2. 选择安装位置（默认 `%LOCALAPPDATA%\Programs\Voltix`）
3. 安装选项：创建桌面快捷方式、开机自动启动（两项以后都能改）
4. 安装完成后可直接启动

安装包自带运行环境，目标电脑**不需要装 Python**。安装会做这几件事：

- 程序写入 `%LOCALAPPDATA%\Programs\Voltix`（当前用户目录）
- 在「设置 → 应用 → 已安装的应用」里登记 Voltix（带图标、版本、大小、发布者）
- 创建开始菜单「Voltix」文件夹（含卸载入口）与桌面快捷方式
- 按选择写入当前用户的开机启动项

> 安装、运行、卸载**都不需要管理员权限**，不会出现 UAC 弹窗，也不改动系统目录与其他账户。

### 3. 免安装版

不想安装可以双击 `dist\Voltix\Voltix.exe`，整个文件夹复制到任意位置都能跑，
删掉即卸载。代价是不会出现在应用列表里，也没有卸载程序。

### 4. 从源码运行

双击 `启动 Voltix.bat`，或命令行 `pythonw run.pyw`。

如果本机 `python` 命令被 Windows 商店占位程序占用（提示 "Python was not found"），
改用随仓库提供的 `启动Voltix-已配置.bat`：它内置了 Python 3.13 与已安装依赖的完整路径，
双击即可运行，不受系统 PATH 影响。

### 5. 自己重新打包

- 只打包免安装版：双击 `打包为EXE.bat`，产物在 `dist\Voltix\`
- 打包含安装向导的安装包：双击 `installer\构建安装包.bat`，
  产物为 `dist\Voltix-Setup-<版本>.exe`（需要 NSIS，脚本会检查路径）

同样提供已配置版本：`打包为EXE-已配置.bat` 与 `构建安装包-已配置.bat`，
内置 Python / 依赖 / NSIS 路径，打包前会自动创建 `dist` 目录。

启动后托盘出现电池图标。Windows 11 默认把新图标放进 `^` 折叠区，
点开折叠区把电池图标拖到任务栏即可常驻。

### 6. 参与协作

仓库已按多人协作配置好（`.gitattributes` 统一换行、`.editorconfig` 统一缩进）。
新成员拉代码后先装依赖，再按下面约定提交：

```bash
git clone <仓库地址> Voltix
cd Voltix
pip install PySide6 winrt-runtime winrt-Windows.Devices.Bluetooth \
            winrt-Windows.Devices.Bluetooth.GenericAttributeProfile \
            winrt-Windows.Devices.Enumeration winrt-Windows.Storage.Streams hidapi
pythonw run.pyw
```

| 约定 | 说明 |
|---|---|
| 分支 | `main` 保持可运行；功能开 `feat/xxx`，修 bug 开 `fix/xxx` |
| 提交 | 一句话说清「改了什么、为什么」，不提交 `dist/`、`build_tmp/`、`__pycache__`（已在 `.gitignore`） |
| 新增品牌 | 在 `voltix/core/providers/vendors.py` 加一个 `Protocol` 子类，解析器必须做帧校验，校验不过返回空而不是猜值 |
| 改设备类型 | 改 `voltix/core/models.py` 的 `guess_kind()` 关键字表，或蓝牙按 HID usage 判定 |
| 提交前 | `python -m compileall -q voltix` 通过；跑一次 `pythonw run.pyw --diag diag.json` 确认各数据源无异常 |

---

## 使用

| 操作 | 说明 |
| --- | --- |
| 单击托盘图标 | 打开 / 收起面板 |
| 点击设备卡片 | 展开趋势与详细信息 |
| 面板右上角 ⟳ | 立即刷新（快捷键 `F5`） |
| 面板右上角 ⚙ | 设置页 |
| `Esc` | 返回 / 收起面板 |
| 右键托盘图标 | 刷新、设置、开机自启、退出 |

### 设置项

| 分组 | 设置 |
| --- | --- |
| 外观 | 主题（跟随系统 / 浅色 / 深色）、强调色、托盘图标样式（图标+数字 / 电池 / 圆环 / 极简） |
| 数据与刷新 | 刷新间隔、排序方式、本机电池开关、罗技接收器支持、其它品牌支持、未上报电量设备、隐藏离线设备 |
| 提醒 | 低电量提醒开关、低电量阈值、告急阈值 |
| 系统 | 开机自启、点击外部收起、演示模式 |
| 关于 | 清空历史、打开数据目录 |

**演示模式**：没有外设时也能看到完整效果，使用 6 台模拟设备，不影响真实数据。

### 命令行参数

| 参数 | 说明 |
| --- | --- |
| `--diag <文件>` | 输出诊断 JSON：Python / 打包环境、蓝牙模块状态、每个数据源的耗时与结果、各品牌协议命中情况 |
| `--hidscan <文件>` | HID 全量探测：本机所有 HID 集合（VID/PID/usage/长度）、罗技通道应答、各品牌协议是否命中与读到的电量 |
| `--selftest <秒>` | 启动后运行指定秒数自动退出，用于验证环境 |
| `--shot <图片> [--dark] [--expand] [--settings]` | 用演示数据渲染界面截图 |

---

## 数据从哪来

| 数据源 | 技术 | 覆盖 |
| --- | --- | --- |
| `bluetooth` | WinRT `DeviceInformation` + GATT 电池服务（含 `0x2BED` 充电状态） | 已配对且支持电量上报的蓝牙 / BLE 外设，**不限品牌** |
| `hidpp` | HID++ 2.0（hidapi） | 罗技接收器（Unifying / Bolt / Lightspeed）下的设备与蓝牙直连设备 |
| `vendor` | 品牌厂商 HID 协议（hidapi，只读） | 见下方品牌表 |
| `hid` | 通用 HID 回退 | 声明标准电量 usage（`0x06/0x20`、`0x85/0x65`）的读百分比；其余设备显示「未知电量」，不再整体消失 |
| `system` | `GetSystemPowerStatus` | 笔记本内置电池 |
| `demo` | 本地模拟 | 仅演示模式 |

### 各品牌协议一览

| 品牌 | VID | 通道 | 取值方式 |
| --- | --- | --- | --- |
| 罗技 | `046D` | HID++ 2.0 | 特征表查询（`0x1004` / `0x1000`） |
| 雷蛇 | `1532` | 90 字节 feature report | class `0x07`，cmd `0x80` 电量 / `0x84` 充电 |
| 雷柏 | `24AE` | 厂商集合 `FF00:0002` | 被动上报，report `0x07` |
| HyperX | `03F0` | 64 字节输出报告 | cmd `0x51` |
| VAXEE | `3057` | `FF05:0001` feature `0x0E` | cmd `0x0B` 电量（5% 步进）/ `0x10` 充电 |
| Compx（Zaopin / Kysona…） | `3554` `260D` | `FF02:0002`，report `0x08` | 先 `0x03` 唤醒再 `0x04` 取电量，带 XOR 校验 |
| 英菲克（Xenta 芯片） | `1D57` | usage `000A:0000` | 被动上报，report `0x03` |
| VK（瓦尔基里 M5 / 87 系列） | `374A` | 厂商集合 `FFFF:0002` | feature `0xF7` 查询，回帧 `resp[2]` 键盘电量 / `resp[3]` 鼠标电量，`resp[4]` / `resp[5]` 为在线状态 |

不在表里的品牌，只要走蓝牙（BLE）就能通过标准 GATT 电池服务读到；
2.4G 接收器用的是各家私有协议，需要按型号补一套插件——见 `voltix/core/providers/vendors.py`，
新增一个 `Protocol` 子类即可，驱动、去重、退避、诊断都不用改。

没有命中具体协议的有线 / 无线 HID 键鼠也会出现在面板里：声明了标准电量 usage 的
直接读百分比，其余显示「—」，不会再因为「读不到电量」而整台设备不显示。

电量读取全部在后台线程串行执行，不会卡住界面；GATT 读取失败会退避 3 分钟，
期间沿用上一次的数值；品牌协议连续 3 次读不到会释放句柄，3 分钟后再试，
期间保留上次读数并标记为「未连接」。

---

## 隐私与权限

Voltix 只围绕「电量」读这几样东西：

| 读取内容 | 用途 |
| --- | --- |
| 蓝牙外设的电池服务（GATT `0x180F` / `0x2A19`，充电状态 `0x2BED`） | 剩余电量、是否充电 |
| 罗技 HID++ 电量寄存器（`0x1004` / `0x1000`） | 剩余电量、是否充电 |
| 第三方品牌接收器的**只读**电量查询（VK / 雷蛇 / 雷柏 / HyperX / VAXEE / Compx / 英菲克） | 剩余电量、是否充电 |
| 本机电池状态（`GetSystemPowerStatus`） | 笔记本电量与充电状态 |
| 设备名称与连接方式 | 在列表里区分不同外设 |

品牌协议只发送公开的「读电量 / 读充电状态」命令，**不发送任何设置、写入、
DPI、宏、灯效或固件指令**（VAXEE 的写标志 `0x02` 在代码里从未使用）。

它不会读取文件、键盘输入、摄像头、麦克风、位置、通讯录或剪贴板；
**没有任何网络请求**——代码里不含 HTTP 客户端、遥测、崩溃上报或更新检查。
设置与电量历史只写入 `%APPDATA%\Voltix`，可随时清空或随卸载删除。

运行权限：读取电量走 Windows 用户态 HID / 蓝牙接口；安装包以当前用户身份运行，
安装、使用、卸载都不需要管理员权限，也不会请求蓝牙配对外的任何系统权限。

---

## 文件结构

```
Voltix/
├─ run.pyw                  启动入口（无控制台）
├─ 启动 Voltix.bat          双击启动
├─ 安装依赖.bat             一键装依赖
├─ voltix/
│  ├─ app.py                应用生命周期、单实例、主题切换、--quit 指令
│  ├─ config.py             配置读写（%APPDATA%\Voltix\config.json）
│  ├─ core/
│  │  ├─ models.py          设备数据模型与类型推断
│  │  ├─ monitor.py         后台轮询线程
│  │  ├─ history.py         电量历史（SQLite）
│  │  ├─ notifier.py        低电量提醒去抖
│  │  ├─ autostart.py       开机自启
│  │  ├─ install_info.py    识别安装版、读取卸载入口
│  │  └─ providers/
│  │     ├─ bluetooth.py    蓝牙 GATT 电池服务
│  │     ├─ hidpp.py        罗技 HID++ 2.0
│  │     ├─ vendors.py      其它品牌协议（雷蛇/雷柏/HyperX/VAXEE/Compx/英菲克）
│  │     ├─ hidio.py        HID 枚举、品牌表、报告读写
│  │     └─ system.py       本机电池
│  └─ ui/
│     ├─ panel.py           主面板、总览卡、滚动区
│     ├─ settings.py        设置页（含数据与权限、卸载入口）
│     ├─ tray.py            托盘图标与菜单
│     ├─ theme.py           配色、字体、样式表
│     ├─ icons.py           全部矢量图标与托盘图标绘制
│     └─ widgets/           ring / card / sparkline / switch / stepper
├─ installer/
│  ├─ Voltix.nsi            NSIS 安装/卸载脚本（向导、快捷方式、应用列表登记）
│  ├─ LICENSE.txt           许可与隐私说明（安装向导第二页显示）
│  ├─ build_installer.ps1   一键构建：PyInstaller + NSIS
│  └─ 构建安装包.bat        双击构建安装包
├─ assets/                  界面预览图与应用图标
├─ dist/Voltix/             免安装版（Voltix.exe + _internal）
└─ dist/Voltix-Setup-*.exe  带向导的安装包
```

---

## 常见问题

**看不到任何蓝牙设备？**
1. 设备需要在 Windows「设置 → 蓝牙和其他设备」里已配对；
2. 设备需要在开机 / 唤醒状态（蓝牙耳机放进充电盒后通常读不到）；
3. 部分设备不实现 GATT 电池服务，系统设置里也看不到电量，这类设备读不到；
4. 检查依赖是否装全：`python -c "import winrt.windows.devices.bluetooth"`。

**托盘图标不见了？**
Windows 11 会把新图标收进 `^` 折叠区，点开折叠区把它拖到任务栏即可常驻。

**读不到设备时怎么排查？**

```bat
python run.pyw --diag diag.json
```

打开 `diag.json` 能看到蓝牙模块是否就绪（`bluetooth_module.ok`）、每个数据源的耗时与返回设备，
以及当前配置。打包版同样支持：`dist\Voltix\Voltix.exe --diag diag.json`。

排查蓝牙时可以加上 `VOLTIX_BT_LOG` 环境变量，把每次建链、查服务的结果写到文件里：

```bat
set VOLTIX_BT_LOG=%TEMP%\bt.log
dist\Voltix\Voltix.exe --diag diag.json
```

> 改蓝牙相关代码时注意：Qt 进程里线程默认落在单线程套间（STA），WinRT 异步完成事件
> 靠消息泵投递，托盘程序没有消息泵，GATT 查询会一直停在 `Started` 直到超时。
> 所有调用 WinRT 的线程要先执行 `from voltix.core.providers.bluetooth import ensure_mta; ensure_mta()`，
> `poll()` 内部已经做过，`--diag` 也因此放在子线程里跑。

**电量数字不更新？**
蓝牙外设通常只在连接时上报电量，且部分设备有缓存。可以点 ⟳ 手动刷新，
或把刷新间隔调到 30 秒以内。

**罗技设备没出现？**

1. 设置里确认「罗技接收器支持」已开启，且装了 `hidapi`（`python -c "import hid"`）；
2. 用接收器连的，确认设备在同一接收器下已配对并能正常使用（接收器最多挂 6 台，索引 1~6）；
3. 跑一次专项探测，把结果发我看：

```bat
python run.pyw --hidscan hid.json
```

`hid.json` 里能看到：枚举到的罗技 HID 集合（按 usage 区分短/长报告通道）、
每个通道上应答的设备索引与协议版本、设备的功能表、读到的电量与充电状态。

**非罗技的无线鼠标没出现？**

1. 先用蓝牙连一次——BLE 走标准 GATT 电池服务，几乎不挑品牌；
2. 2.4G 接收器用的是各家私有协议，目前覆盖 **VK / 雷蛇 / 雷柏 / HyperX / VAXEE / Compx（Zaopin、Kysona 等）/ 英菲克**；
3. 其它 HID 键鼠现在也会显示为一张「未知电量」卡片；如果设备声明了标准电量 usage，
   会直接显示百分比。想加新品牌的私有协议，跑一次全量探测并保留 `hid.json`：

```bat
python run.pyw --hidscan hid.json
```

`hid.json` 分三块：`logitech`（罗技通道探测）、`vendor`（各品牌协议是否命中、读到的电量）、
`vendor.hid_devices`（本机全部 HID 集合的 VID/PID/usage/产品名）。有这份就能照着补一个协议。

**为什么 Lightspeed 接收器要特殊处理？**

罗技把 HID++ 的短报告（7 字节，ID `0x10`）和长报告（20 字节，ID `0x11`）拆到了两个 HID 集合
（`0xFF00/0001` 与 `0xFF00/0002`）。G502 X 这类新鼠标**只在长报告集合上应答**，
只往短报告集合发请求会一直读不到——Voltix 会优先挑长报告集合，写失败再自动退回短报告。

**读到的电量准吗？**

`0x1004`（UNIFIED_BATTERY）是设备自己上报的百分比，直接采用；
只有老设备只有电压（`0x1000`）时，才按锂电池曲线估算，卡片上会标「估算」。

**开机自启没生效？**
检查 `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run` 下是否有 `Voltix` 项；
安装版会写当前用户的启动项，程序启动时也会校正路径，一般不需要手动处理。

**双击安装包，Windows 提示「已保护你的电脑」？**
安装包没有购买代码签名证书，SmartScreen 会对新程序提示风险。点「更多信息」→「仍要运行」即可；
也可以右键安装包 → 属性 → 勾选「解除锁定」。

**安装后在「应用和功能」里找不到 Voltix？**
在搜索框输入 `Voltix`。安装信息登记在当前用户下，列表里可能显示「仅当前用户」，属正常现象。

**换一台电脑要带什么？**
只带 `Voltix-Setup-1.1.2.exe` 一个文件即可，安装包已包含 Python 运行时与全部依赖。
配置和电量历史在 `%APPDATA%\Voltix`，属于本机数据，不会跟随安装包。

---

## 卸载

**安装版**（三个入口，效果相同）

1. Windows「设置 → 应用 → 已安装的应用」→ 搜 `Voltix` → 卸载
2. 开始菜单 → `Voltix` → `卸载 Voltix`
3. 打开 Voltix 设置页 → 「数据与权限」→ 卸载 Voltix

卸载程序会先关闭正在运行的实例，再移除程序文件、开始菜单与桌面快捷方式、开机启动项和注册表登记。
确认页有一个「同时删除设置与电量历史」的勾选项：

- 不勾选（默认）：保留 `%APPDATA%\Voltix`，以后重装能接着用
- 勾选：连配置和电量历史一起删掉

静默卸载（升级部署用）：`"%LOCALAPPDATA%\Programs\Voltix\uninstall.exe" /S`，默认保留数据。

**免安装版**

1. 右键托盘图标 → 退出；
2. 删除 Voltix 文件夹；
3. 需要的话再删 `%APPDATA%\Voltix` 与注册表 Run 项 `Voltix`。