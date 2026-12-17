# M8T 桌面与 QQ 帧检测 / M8T frame checks

[Frame Lab · 独立 APK](cores/README.md) 用模拟列表测主线程和四个工作线程。实际应用仍用下方电脑工具测量。See the [standalone CPU and frame experiment](cores/README.md#english) for the synthetic workload.

开发者可另看[定时线程池独立实验](timers/README.md)和匿名样本。See the [standalone timer benchmark](timers/README.md#english) for reproducible developer tests.

1.2 预览版新增[多应用测量说明](../docs/SYSTEM.md)。See [system and app testing](../docs/SYSTEM.md#english) for the 1.2 preview.

这是电脑上的可选工具。需要 Python 3.10+、可信的 Android SDK Platform-Tools 和一台已授权 USB 调试的山灵 M8T。以 Android 13、固件 1.76、系统桌面和 QQ 音乐标准版 21.0.7.3 为参考。从工具包根目录运行，若 adb 不在 PATH，追加 `--adb "你的 adb 程序完整路径"`。终端提示使用中文。

Optional desktop tool for Python 3.10+, trusted Android SDK Platform-Tools and one USB-authorized Shanling M8T. Reference configuration is Android 13, firmware 1.76, stock launcher and standard QQ Music 21.0.7.3. Run from the toolkit root. Append `--adb "path to adb executable"` when needed. Interactive prompts are in Chinese.

| 命令 / Command | 用途 / Purpose |
|---|---|
| `python bench/system_report.py` | 只读历史帧统计 / Read graphics history |
| `python bench/launch_history.py com.apple.android.music` | [只读首次显示记录 / Read recent first displays](LAUNCH.md) |
| `python bench/player_idle.py com.tencent.qqmusic` | [停播后的主进程、子进程与冻结状态 / Player CPU and freeze flags](IDLE.md) |
| `python bench/cache_window.py com.apple.android.music.classical` | 观察 165 秒缓存和 CPU 状态 / Read cache and CPU counters for 165 seconds |
| `python bench/app_window.py com.apple.android.music` | 手动打开 Apple Music，可能续播 / Manual 20-second sample, playback may resume |
| `python bench/app_window.py com.android.settings --scroll` | [手动滑动并核对实际显示时间 / Check a scroll against displayed frames](SCROLL.md) |
| `python -B bench/test_system.py` | 多应用模拟测试 / Synthetic system checks |
| `python bench/frames.py` | 桌面三次 / Three Home trials |
| `python bench/frames.py --compare` | 调整前后三次各一组 / Three trials before and three after a manual change |
| `python bench/frames.py --qq` | QQ 标准版一次 / One standard QQ Music sample |
| `python -B bench/test_frames.py` | 纯模拟离线测试 / Synthetic offline tests only |

默认仅在 PATH 的绝对目录中查找 adb（Windows 使用 adb.exe）。命令只使用本机 ADB 服务与 USB 设备。若需要指定程序，使用可信的完整路径。

Default lookup uses only absolute PATH entries for adb (adb.exe on Windows). The bridge uses the local ADB server and USB transport. To override lookup, supply the full path to a trusted executable.

### 桌面 / Home

工具只核对系统「设置」的应用包名，无法区分首页与子菜单。请自行确认停留在首页。

The check identifies the Settings package only. Make sure the top-level Settings page is open.

1. 预热一次，从系统设置按 Home 返回同一页。保持亮屏、设备温度和联网状态接近。每轮先进入系统「设置」首页，静置 2 秒，在电脑按回车。
2. 看到下一条提示再按播放器 Home 一次，静置 2 秒后在电脑按回车。每组重复三轮。比较模式在两组间等待，自己只改一个项目并预热，再按回车继续。工具不替你移动或删除组件。
3. 每次核对焦点、进程和累计统计，按 IntendedVsync 去重，只取比基线最新时间更晚的帧。以唯一标志 1 帧为起点，取其后 700 毫秒内（含起点）标志 0 和 1 的 FrameCompleted − IntendedVsync 最大值。再取三次中位数。历史实验从系统恢复事件开始计时，伴随独立追踪。本工具的起点不同，手动测试无法严格复刻历史数值。

Warm up by returning from Settings to the same desktop page once. Keep the screen on and conditions similar. Each trial starts on the system Settings main page. Wait two seconds and press Enter on the computer. At the next prompt press Home on the player once, wait two seconds, then press Enter. In comparison mode make one manual change between groups, warm up again and press Enter. The tool reports the median of three per-trial maximum frame durations in a 700 ms window starting at the unique new flag-1 frame. The original experiment anchored on the system resume event. Treat these as separate measurements.

### QQ 音乐 / QQ Music

确认耳机音响已安全放好，可能自动续播。在桌面静置后按回车，看到提示立即手动点击标准版普通图标，保持屏幕点亮、停留主界面约 20 秒。工具不会退出应用。读主进程累计直方图差值，按 1000 毫秒及以上各档合计慢帧，避免仅看末尾 120 帧。已有进程与原先没有进程的样本须分开看。起初未查到进程时只能报告末次进程累计值，期间若多次启动可能漏算。手动反应、后台绘制和读取延时都可能影响范围。无法证明冷启动类型、触摸时延、音频是否中断或卡顿原因。

Prepare for possible automatic playback. Press Enter while on the desktop. At the next prompt tap the ordinary standard QQ Music icon immediately. Stay on the main screen for about 20 seconds. The tool compares the main process histogram, counting new frames and bins of at least 1 second. Compare like starting states only. With no initial process the final process total may miss an intervening restart. Timing includes human reaction and sampling overhead. These metrics do not measure touch latency or audio quality.

### 范围与隐私 / Scope and privacy

`frames.py` 只读设备型号、版本、当前焦点和目标进程绘制统计。预览版的 `system_report.py` 还在内存中筛选系统图形历史，`app_window.py` 读取压力、换页、温控与性能服务错误，`cache_window.py` 检查应用 UID 状态、进程 CPU、冻结标记和屏幕唤醒状态。无设备写入、重置、强停、远程点击、安装、联网提交或原始日志保存。ADB 自身可能在电脑启动服务或生成调试密钥。使用后可关闭 USB 调试。读数不完整、焦点变化、计数回退、帧表滚动疑似丢帧、格式不符或单次输出超 4 MiB 时可能拒绝本轮。先关闭浮窗，回桌面预热，再试。已用实机帧样本检查解析并抽查一次助手返回桌面。完整交互流程未在实机验证。

`frames.py` reads model, firmware, focus, target process and graphics statistics. The new observers also process graphics history, resource pressure, paging, thermal state, filtered performance failures, UID state, CPU counters, freeze flags and wakefulness. They issue no writes, resets, force-stops, playback commands or taps, and save no raw logs. ADB itself may start a local server or create debugging keys. Disable USB debugging afterwards if desired. Missing data, changed focus, counter resets, suspected buffer loss, unsupported formats or more than 4 MiB per read can invalidate a trial. Dismiss overlays and warm up again. Checked with synthetic tests and real frame statistics including one return from the helper. The full interactive flow has not been tested end to end.

1.1.0 会忽略明确无焦点的副显示器，仍要求主屏唯一活动。若副屏也有活动窗口，测试停止。Only explicitly idle secondary displays are ignored. The primary display must have the only active focus.
