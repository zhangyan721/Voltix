# Voltix 代码库架构梳理（v1.1.1）

> 基于源码通读整理，覆盖 29 个 Python 文件、约 6000 行代码。文中的 `文件:行号` 均可直接跳转核对。

> **状态说明（2026-12-12）**：本文是 v1.1.1 时点的架构快照，正文保留当时的文件结构与行号。当前版本为 1.1.2，协议层已新增 VK（瓦尔基里）2.4G 接收器协议（`VkProtocol`，VID `374A`）与通用 HID 回退，`vendors.py` / `hidio.py` 等文件行号可能已变动。最新环境与验证状态见 `docs/Voltix-开发环境说明.md`。

## 1. 定位与技术栈

Voltix 是一个**纯离线**的 Windows 托盘工具：读取蓝牙 / 2.4G 接收器 / 本机电池的电量，用自绘面板与动态托盘图标展示，并在低电量时发系统通知。

| 维度 | 选型 | 证据 |
| --- | --- | --- |
| 语言 / 运行时 | Python 3.10+（开发环境 3.13） | `README.md:72` |
| GUI | PySide6-Essentials（Qt），无 .ui 文件，全部 `paintEvent` 自绘 | `voltix/ui/panel.py:59` |
| 蓝牙 | WinRT（pywinrt，回退 winsdk）+ GATT 电池服务 | `core/providers/bluetooth.py:74-90` |
| HID | hidapi（Python 绑定），可缺省降级 | `core/providers/hidio.py:18-21` |
| 存储 | JSON 配置 + SQLite 历史 | `config.py`、`core/history.py` |
| 打包 | PyInstaller（`Voltix.spec`）+ NSIS（`installer/Voltix.nsi`） | 根目录 |

体积分布很不均衡：`ui/` 约 2600 行，`core/providers/` 约 2200 行，其余（app/config/history/notifier）约 900 行。**协议适配层和自绘 UI 各占半壁**，这是本项目的结构性特征。

## 2. 启动链路

入口是 `run.pyw` → `voltix.app.main()`（`app.py:443`）。`main()` 在创建 `QApplication` 后按参数分流，**六条互斥分支 + 一条主流程**：

```
--version   → 打印版本退出
--hidscan   → HID 全量探测，写 JSON 退出（不建界面）
--diag      → 环境+各数据源耗时/结果，写 JSON 退出
--shot      → 用演示数据渲染截图后退出
--quit      → 向已运行实例发 quit 指令，供安装/卸载调用
(默认)      → 单实例检测 → VoltixApp → QLocalServer → app.exec()
--selftest  → 主流程 + N 秒后自动退出
```

几个值得注意的启动细节：

- **单实例靠 QLocalSocket 而非互斥量**：`_send_command(b"show")` 能连上就说明已有实例，直接退出；已有实例收到消息后 `reveal_panel()` 而非切换（`app.py:209-215, 273-298`）。这样"重复启动"和"安装前退出"共用同一套 IPC。
- **高 DPI 与任务栏身份**在 `QApplication` 之前设置（`app.py:448-455`）：`PassThrough` 缩放策略 + `SetCurrentProcessExplicitAppUserModelID`，后者决定任务栏图标归组。
- `--diag` 刻意在**子线程**里跑（`app.py:381-409`），原因见第 7 节。

## 3. 分层结构

```
                    ┌─────────────────────────────┐
   entry            │ run.pyw → app.main()        │
                    │ 参数分流 / 单实例 / 生命周期 │
                    └───────────┬─────────────────┘
                                │
        ┌───────────────────────┼────────────────────────┐
        │                       │                        │
   ┌────▼─────┐          ┌──────▼──────┐          ┌──────▼──────┐
   │  ui/     │          │   core/     │          │  横切状态   │
   │ Tray     │◄─Signal──│  Monitor    │          │ Config      │
   │ Panel    │          │  (QThread)  │          │ History     │
   │ Settings │          │  Provider-  │          │ Notifier    │
   │ widgets  │          │  Manager    │          │ Autostart   │
   └──────────┘          └──────┬──────┘          └─────────────┘
                                │
              ┌─────────────────┼──────────────────┬────────────┐
        ┌─────▼─────┐    ┌──────▼─────┐    ┌───────▼────┐  ┌────▼────┐
        │ bluetooth │    │   hidpp    │    │  vendors   │  │ system  │
        │ WinRT GATT│    │ HID++ 2.0  │    │ 6 套品牌协议│  │ ctypes  │
        └───────────┘    └─────┬──────┘    └──────┬─────┘  └─────────┘
                               └──── hidio.py ─────┘
                               HID 枚举/开关/报告读写/品牌表
```

依赖方向是单向的：`ui → core → providers → hidio`，`config/models` 被各层引用。**没有反向依赖**，UI 不直接调用任何 Provider，这是这套结构最值得保留的性质。

`app.py` 是唯一的装配层：它持有 `Config / History / Notifier / Tray / Panel / Monitor` 六个对象的生命周期，并把它们的信号连起来（`app.py:44-78`）。

## 4. 核心数据流

一次刷新是"后台串行采集 → 聚合去重 → 信号回主线程 → 差量更新 UI"：

```
QThread.run()  ─────────────────────────────────────────────
  loop:
    started_scan.emit()
    devices = ProviderManager.poll_all()      # 串行，逐源 try/except
    history.record(devices)                   # 仅 keep_history
    ready.emit(devices, elapsed)
    _wake.wait(refresh_seconds)               # 可被 refresh() 提前唤醒
─────────────────────────────────────────────────────────────
  → Monitor.devices_changed (Qt 信号，跨线程排队到主线程)
  → app._on_devices()
      ├─ panel.set_devices()   → 卡片差量更新 + 总览卡
      ├─ tray.update_state()   → 重绘托盘图标 + tooltip
      └─ notifier.check()      → 返回待弹通知，tray.showMessage()
```

关键点：

- **采集完全串行**（`monitor.py:52`）。总周期 = 各源耗时之和 + 间隔，不是固定节拍。蓝牙预算 8 次读、HID 逐设备读写，设备多时单轮可能接近甚至超过 `refresh_seconds`。
- **`_wake` 事件同时承担"定时"和"立即刷新"**（`monitor.py:32-38, 66-67`），一个 Event 解决两种唤醒源，比 QTimer 更省。
- 间隔下限硬编码 `max(10, ...)`（`monitor.py:65`），与 `Config.clamp()` 的 10~3600 一致。
- 历史记录**不阻塞**刷新：失败静默吞掉（`monitor.py:58-62`）。

## 5. Provider 契约

基类极简（`providers/base.py:28-42`）：`key / title / available() / poll() / close()`，约定 **`poll()` 必须自己吞异常**——这样 `ProviderManager` 的 `try/except` 只是最后一道兜底（`base.py:65`）。

四个实现的"缓存 + 退避"策略差异很大，这是理解读不到设备时行为的关键：

| Provider | 发现/缓存 | 失败退避 | 失败时的对外语义 |
| --- | --- | --- | --- |
| `bluetooth` | 设备目录 60s 重扫（`bluetooth.py:357`） | 失败 1/2/3 次 → 20/60/180s（`bluetooth.py:386-392`） | 沿用上次读数；5 分钟内读到过才算"已连接"（`bluetooth.py:393, 404`） |
| `hidpp` | 发现结果落盘缓存，TTL 6h；连续 4 轮无数据即重扫（`hidpp.py:35, 420`） | 单次读取超时重试一次（`hidpp.py:375-376`） | 回退 `self._last` 上一次读数，仍标 `connected=True`（`hidpp.py:443-450`） |
| `vendors` | 有设备时 120s 才重扫（`vendors.py:447, 516`） | 连续 3 次失败 → 释放句柄，180s 冷却（`vendors.py:531-537`） | 未满 3 次沿用上次样本；满 3 次该设备直接消失 |
| `system` | 无状态 | 无 | 一次 `GetSystemPowerStatus` |

三个值得注意的实现决策：

1. **蓝牙每次都带"预算"`budget = 8`**（`bluetooth.py:369-377`）：一轮最多唤醒 8 台设备做 GATT 读取，避免设备多时单轮无限拉长。代价是设备超过 8 台时，排在后面的设备读数会变旧。
2. **HID++ 的短/长报告双通道**是本项目最硬的技术点：Lightspeed 接收器把 7 字节短报告和 20 字节长报告拆到两个 HID 集合，G502 X 类设备只在长报告集合应答。`_Channel` 用 `long` 标记并优先长报告、写失败退回短报告（`hidpp.py:54, 69-187`）。
3. **品牌协议靠 `match()` 自报家门**（`vendors.py:57`），`PROTOCOLS` 列表顺序即优先级，新增品牌只需追加一个 `Protocol` 子类，驱动层零改动——这是 README 里承诺的扩展点，代码确实兑现了。

## 6. 去重与排序：两阶段

`ProviderManager.poll_all()`（`base.py:49-69`）做两件事，顺序很重要：

**第一阶段按 `id` 去重**。各 Provider 的 id 命名空间互不重叠，天然不会撞车：`bt:{MAC}`、`hidpp:{路径}:{索引}`、`hid:{VID}:{PID}:{接口}`、`system`。唯一冲突来源是同一 Provider 内部重复，所以这一层几乎是空转，真正起作用的是第二阶段。

**第二阶段按设备名归一化合并**（`base.py:73-104`）。规则很克制：

- 抹掉品牌/品类/连接词后比对型号串（`_norm_name`，正则见 `base.py:15-19`）；
- 归一化后长度 < 3 直接放弃（避免空串把一堆设备并成一条）；
- **只在"恰好两条、且一条蓝牙一条接收器"时合并**，刻意不处理三条及以上——因为"两只同型号鼠标 + 一个蓝牙"会被误并成一只。
- 保留有一条有电量的，另一条写进 `extra["also"]` 供 UI 显示。

最后按 `(是否有电量, 电量)` 升序排（`base.py:68`），所以**没电量的设备永远沉底**，电量最低的排最前，直接对齐"一眼看哪个快没电"的产品目标。

## 7. 线程模型与 WinRT 的坑

这是全项目最容易踩、也最容易忘的一条：**PySide6 初始化 OLE 后，新线程默认落在 STA 套间；STA 的 WinRT 异步完成回调依赖消息泵，而托盘程序没有消息泵**，GATT 查询会一直停在 `Started` 直到超时。

处理方式写在 `bluetooth.py:43-60` 的 `ensure_mta()`：用 `init_apartment(MULTI_THREADED)` 显式切 MTA，完成后回调走 RPC 线程，不依赖消息泵。调用点有三处——`_Worker.run()` 经 `poll()`、`--diag` 的子线程、`--hidscan`。

配套的是 `_await()`（`bluetooth.py:93-114`）：不 await，而是**轮询 `op.status`** 直到 `Completed` 或超时，并把状态码写进 `VOLTIX_BT_LOG`。这个函数是理解"为什么不能直接 `.get()`"的关键。

线程边界很干净：**只有 `_Worker` 一个线程碰硬件**，主线程只做渲染。跨线程只通过 Qt 信号。唯一打破这条规则的是 `History`——单连接 `check_same_thread=False`（`history.py:22`），worker 线程写、主线程在展开卡片时读（`card.refresh_series`）。

## 8. 状态与持久化

| 数据 | 位置 | 生命周期 | 写入方式 |
| --- | --- | --- | --- |
| 配置 | `%APPDATA%\Voltix\config.json` | 持久，随卸载可删 | 每次 `update()` 全量写，先写 `.tmp` 再 `replace` 原子替换（`config.py:80-87`） |
| 电量历史 | `%APPDATA%\Voltix\history.db` | 持久 | 同值且间隔 < 600s 不重复落库（`history.py:46`） |
| HID++ 发现结果 | 缓存 JSON | 6h TTL，带 `CACHE_VERSION` 校验 | 发现后整体覆写（`hidpp.py:352-364`） |
| 退避/上次读数 | 各 Provider 内存字典 | 进程内 | — |

`Config` 是 dataclass + `clamp()` 兜底（`config.py:89-98`），加载时**只接受已知字段**并静默丢弃未知键，天然兼容旧版本配置。`config_version` 保留了一个迁移钩子（v1→v2 改默认托盘样式），这是后续加字段时可以继续用的模式。

**没有加锁**。`Config` 被主线程和 worker 线程同时读（`refresh_seconds`、`keep_history`），靠 GIL 和"读到旧值也不致命"的性质容忍。这是有意为之的务实选择，但意味着改配置后最多要等一轮才生效。

## 9. UI 组织

```
Tray (QSystemTrayIcon)          PanelWindow (QWidget, 无边框浮层)
 ├ 4 种动态图标（icons.tray_pixmap）  ├ HeroCard      总览：平均/设备数/最低/充电中
 ├ tooltip：前 5 台最低电量           ├ 筛选 Chip   全部/键鼠/音频/游戏/其它 + 计数
 └ 右键菜单 6 项                     ├ DeviceCard   圆环 + 类别图标 + 详情折叠
                                     └ SettingsPage 六组设置
```

**卡片是差量复用的**（`panel.py:528-565`）：以 `d.id` 为键，已存在就 `set_reading()` 动画过渡，不存在才 new，消失的 `deleteLater()`。这让每秒级刷新不闪屏，也保住了展开状态。这条是渲染层的核心不变量。

**主题是"两套并行"的**：`palette()` 返回颜色字典供自绘代码用，`qss()` 生成样式表给标准控件用（`theme.py:61, 104`）。改主题时 `app.py:154-164` 直接**销毁旧 Panel 重建**，而不是逐个控件刷色——简单粗暴但有效，代价是丢失展开状态和滚动位置（换主题这种低频操作可以接受）。注意 `tray` 是复用的，只调 `set_palette()`。

一些刻意的观感处理：面板高度随设备数自适应（`_fit_height`）、列表上下边缘随滚动渐隐（`_Fade` + `_ScrollArea._sync_fades`）、点击外部收起（`_maybe_autohide`）、`Esc` 层级返回（`keyPressEvent`）。

## 10. 打包与分发

两条产物流线：

- **免安装版**：`打包为EXE.bat` → PyInstaller（`Voltix.spec`）→ `dist\Voltix\`；
- **安装包**：`installer\构建安装包.ps1` → PyInstaller + NSIS → `dist\Voltix-Setup-<版本>.exe`。

安装版刻意做到**全程免管理员权限**：写 `%LOCALAPPDATA%\Programs\Voltix`、注册 `HKCU` 的卸载项与 Run 项、开始菜单与桌面快捷方式。`install_info.py` 负责识别"当前是不是安装版、卸载程序在哪"，供设置页的卸载按钮调用。

## 11. 结构性问题（按影响排序）

以下是从代码里读出来的、不是猜的：

**① 单轮扫描可能超出刷新间隔，且没有节拍补偿。** `_Worker` 用"扫描耗时 + 等待间隔"而不是"固定周期"（`monitor.py:47-67`）。设备多、蓝牙有超时时，实际刷新周期可能是设定值的 2~3 倍，而 UI 上"下次刷新"的语义仍是设定值。修法：记录 `t0`，`wait(max(1, interval - (now - t0)))`。

**② `Monitor` 重建会打断正在进行的扫描。** 改刷新间隔、开关数据源都会 `_restart_monitor()`（`app.py:173-175`），旧 worker 会把句柄交给自己收尾（`monitor.py:107-120`）。设计上安全，但**每次改设置都重新枚举全部设备**，在设备多时可感知地卡一下。更省的做法是把"间隔"和"数据源开关"分开处理：前者只需更新 `_cfg`，不必重启。

**③ `ui/panel.py` 过重。** 728 行里同时塞了 `_Root` / `_Fade` / `_ScrollArea` / `HeroCard` / `PanelWindow` 五个类，且 `_screenshot()` 直接摸 `panel._cards` 私有成员（`app.py:354`）。如果面板还要加功能，建议先把 `HeroCard`、空态卡、筛选条拆到 `ui/widgets/`。

**④ 历史库跨线程无锁。** `check_same_thread=False` + 单连接（`history.py:22`），worker 写、主线程读。SQLite 默认串行化模式下短查询通常没事，但 `record()` 里是"读一条 → 判断 → 插一条 → commit"的多语句序列（`history.py:42-52`），与 UI 的 `series()` 交错时理论上可能 `database is locked`（虽然被 `except sqlite3.Error` 吞了，表现为趋势图偶发空白）。要么给 `History` 加一把 `threading.Lock`，要么让历史只由 worker 线程读。

**⑤ 三台以上同型号设备不合并。** 规则是"恰好两条"（`base.py:87`），所以蓝牙鼠标 + 接收器鼠标 + 另一只同型号有线鼠标会显示成两条重复。这是**为了正确性牺牲了完备性**的合理取舍，但如果用户反馈重复，可以升级成"按 (归一化名, 槽位数) 分组 + 匈牙利式配对"。

**⑥ 无自动化测试。** 仓库里没有 `tests/`，验证依赖 `python -m compileall` + `--diag` 人工看 JSON + `--selftest` 冒烟。协议解析（帧校验、电压换算、XOR）是**最适合单测**的部分：`vendors.py` 的 `_parse(data)` 全是纯函数，`_voltage_to_percent()` 也是，只要喂字节串就能测。建议优先补这一层，成本极低。

**⑦ 品类识别是巨型关键字表。** `guess_kind()` 有约 90 个型号词（`models.py:201-245`），`brand_of()` 另有一张 35 条的品牌表，两表部分重叠。新设备上市就要改代码。短期可接受（离线、无网络可查），长期考虑改为"数据文件 + 后缀匹配规则"。

**⑧ 品牌协议失败即静默消失。** `vendors` 连续 3 次失败直接 `pop` 掉设备（`vendors.py:531-537`），用户看到的是卡片凭空消失而不是"未连接"。`bluetooth` 的处理更友好（保留卡片标未连接）。两者语义不一致，建议对齐。

## 12. 扩展路径

**加一个品牌协议**（最高频改动）：
1. `vendors.py` 里写一个 `Protocol` 子类，实现 `match(info)` 与 `read(dev, info, first) -> Sample`；
2. 帧校验必须做，校验不过返回 `None` 而不是猜值；
3. 加进 `PROTOCOLS` 列表（顺序即优先级）；
4. 用 `--hidscan` 拿真实报文验证。

**加一个数据源**：实现 `Provider` 子类（`available/poll/close`），在 `providers/__init__.py:25-35` 的 `build_manager()` 里按配置挂载，再往 `Config` 加开关字段即可。

**改品类判定**：`models.py` 的 `guess_kind()` 关键字表；蓝牙设备还会走 HID usage 二次判定（`bluetooth.py:314-347`）。

**改外观**：`theme.py` 的 `palette()` 加色板、`qss()` 加样式；新控件放 `ui/widgets/`，遵循"传 palette 字典、自己 `paintEvent`"的既有约定。

## 13. 如何验证改动

```bat
python -m compileall -q voltix        :: 语法自检
python run.pyw --diag diag.json       :: 各数据源耗时/结果/蓝牙模块状态
python run.pyw --hidscan hid.json     :: HID 全量探测 + 各品牌协议命中情况
python run.pyw --selftest 8           :: 起界面跑 8 秒自动退出
python run.pyw --shot out.png --dark  :: 渲染截图，改 UI 时对比
```

改蓝牙相关代码时记得带上 `VOLTIX_BT_LOG=%TEMP%\bt.log`，并确认调用线程执行过 `ensure_mta()`。

---

**一句话总结**：这是一套"一个采集线程 + 一组可插拔 Provider + 一个差量渲染的浮层"的小型桌面应用，边界清晰、异常处理彻底，真正的复杂度集中在两类地方——**各家私有 HID 协议的帧解析**，和 **WinRT 在线程套间上的脾气**。改代码时只要守住三件事：`poll()` 自己吞异常、新线程先 `ensure_mta()`、卡片按 id 复用不重建，就不会破坏现有结构。