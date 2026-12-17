# M8T 已有任务切回 · Returning to a running app

[预览版首页](../../README.md) · [English](#english) · [USB 脚本](../../adb/return.sh) · [复算](verify.py)

**在两款已打开的应用间往返，先试双击最近任务键。** 这台 V1.76 使用三键导航，双击方形键能回到上一项。实机验证用 Android 模拟按键。切回前请确认上一项是你想打开的应用，播放器可能自动续播。

| 场景 | 建议 |
| --- | --- |
| 经常在两个应用间切换 | 双击最近任务键。可以省去找图标的步骤 |
| 想在多个应用中选一个 | 从最近任务中选择，或试用[快切通知](../../quick/README.md) |
| 电脑已通过 USB 连接，想保留当前页面 | 可用下方脚本调回已有任务，运行前先确认音响、耳机和当前任务状态 |
| 应用已被系统回收或当前页是登录、详情等子页面 | 使用原应用。脚本遇到不符合条件的任务就停止 |

## 电脑端调回

这是预览分支中的独立脚本。适配原厂 **Shanling M8T V1.76、Android 13、所有者用户 0**，使用普通 ADB shell。不需要 Root。无常驻程序，不写系统参数，不清任务。源文件和 JAR 都不可用于系统升级。

1. 在可信电脑上安装 [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools)，仅连接一台播放器。在播放器允许本次 USB 调试。
2. 下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)并解压。打开系统设置首页，再按 Home。保持解锁。
3. 进入源码根目录。在 Windows 命令提示符、macOS 或 Linux 终端运行下面的第一行。PowerShell 需要前缀 `cmd.exe /d /c` 并用双引号括住整条命令。
4. 只有确认可以切换、未在操作其他窗口且可以安全出声时才执行第二行。把两行的最后一个单词改为同一个目标即可更换应用。脚本不会发送媒体键。

```sh
adb -d shell -T sh -s -- check settings < adb/return.sh
adb -d shell -T sh -s -- return-audio-ready settings < adb/return.sh
```

| 参数 | 应用 | 参数 | 应用 |
| --- | --- | --- | --- |
| `settings` | 系统设置 | `toolkit` | 流畅助手 |
| `qq` | QQ 音乐标准版 | `lite` | QQ 音乐简洁版 |
| `apple` | Apple Music | `classical` | Apple Music Classical |
| `tidal` | TIDAL | `spotify` | Spotify |
| `shanling` | 山灵音乐 | `viper` | 酷狗蝰蛇 |

- **Eligible** 表示存在合格的后台任务。第一行只检查任务，熄屏时也可检查。**Visible** 表示切换请求后同一进程、同一任务仍在且可见。**STOP** 会给出停止原因。若已发出请求但无法确认，请查看播放器。不会重试或回退到冷启动。
- 脚本只尝试调回唯一、后台、全屏且入口一致的单活动任务。它核对进程、任务 ID、可见性、锁屏状态和顶层组件。检查与执行有时间差，期间应用可能被系统终止或自行跳转。请勿一边操作屏幕一边执行。多窗口、独立进程、临时启动页或不同固件可能无法匹配。
- 实机完整脚本只调回了系统设置，QQ 标准版仅通过只读检查。其余应用列为可检测目标，未逐一验证。停留在设置首页时再次请求被拦下。完整调用约 **1.41 秒**，含 USB、检查和 0.4 秒事后等待。下方几十毫秒的差异只描述系统内部的一段切换。
- 任务解析在设备上进行，正常输出仅有目标包名与结果。无联网、文件写入或设备标识采集。按 Home 或从最近任务返回即可。页面、进度或播放记录由目标应用决定。操作后可断开 USB 并按原习惯关闭调试。

## 实测切换时间

一台 V1.76，三项动画关闭，系统设置与 M8T Toolkit 1.2.0-beta.2 交替。每个方向每种方式 3 次。第二轮不运行总线采样器。[逐次记录](switches.csv)开头的 `first` 仅作起始检查，未纳入热切换。

| 调回方式 | 设置恢复 / 首帧 | 助手恢复 / 首帧 |
| --- | ---: | ---: |
| I · 模拟图标的普通启动请求 | 30 / 130.9 ms | 41 / 119.7 ms |
| R · 双击最近任务键 | 43 / 131.2 ms | 68 / 138.2 ms |
| F · 系统直接调回已有任务 | 33 / 97.4 ms | 35 / 85.6 ms |

起点统一取系统开始暂停来源活动的 `wm_pause_activity`，终点分别取目标的 `wm_on_resume_called` 和 SurfaceFlinger 首次呈现对应应用帧的时间。以帧完成时间匹配同一窗口的应用与合成器记录。表内为中位数，18 次均匹配。普通请求让设置收到 3 次新 Intent，另外两种方式均为 0。助手三种都为 0。

匿名表中的 `pause`、`resume` 是相对命令开始的毫秒数。两事件之差与单调时钟记录的 `switch_ms` 允许有 3 ms 的转换偏差。`earliest_us` 和 `present_us` 为暂停后首个应用帧完成和首个目标帧呈现时刻，以微秒计。`valid` 表示两者通过同一帧的就绪时间匹配。`old` 标记缓冲区里是否另有早于暂停的帧。`sf_n` 是此后 1.1 秒内读到的目标呈现条数，可能只覆盖窗口的一部分。

I 发送 MAIN/LAUNCHER 和标志 0x10200000，R 使用 Android `input keyevent --doubletap KEYCODE_APP_SWITCH`，F 使用系统 shell 的 `am task focus`。每次先确认最近两项恰为这两个应用。三个方式都从已运行的应用出发。未计入按键、查找图标、命令解析或安全检查，也没有测音乐播放页和内容就绪。样本量小，不据此推荐全局替换启动方式。

## 固件报错与内存调速

[另一轮](starts.csv)按同一顺序做 18 次热切换，另测一次新装助手首开和两次仅结束助手进程后的冷启动。使用 [BusRead.java](BusRead.java) 每约 20 ms 读取总线与处理器策略。每次共 200 点，读线程本身占单核约 5.05%（中位数）。[公开记录](bus.csv)保留命令前 750 至后 400 ms 的 1,203 个采样点。两轮数据独立，不能逐行拼成一条因果链。

- 首开与两次冷启动均出现旧 DDR 请求失败。首开时总线已在最高档。其余两次在命令后 58 / 91 ms 记录失败，125 / 167 ms 首次采到最高档。
- 18 次热切换均出现 CPU 请求失败。4 次在命令前已读到最高总线档位，其余 14 次在命令后 119–219 ms 首次读到最高档，中位数 135 ms。21 个窗口分别采到了总线最高档 1804000、大核策略最高档 2016000 kHz 和 4 个活跃大核。三项峰值未必同时出现。
- 记录为 `bus_dcvs/DDR/cur_freq`、`policy4/scaling_cur_freq` 和 `cpu4/core_ctl/active_cpus` 的离散读数，不能证明实际物理时钟、持续带宽、性能请求生效或无卡顿。[固件错误计数](../../adb/CHECK.md)按性能服务进程和标签筛选，对齐命令前 5 至后 1600 ms。没有单次调用标识，不能确定每条错误的发起应用。没有写入厂商节点或改变频率、温控和冻结策略。

## 离线复算

在源码根目录运行。Python 3.10+ 复算匿名指标和脚本保护条件，Windows 另需 Git Bash。最后一条是可选构建，需 JDK 17 或 21、SDK Platform 33、Build Tools 34.0.0。三条均不连接播放器。

```sh
python -B bench/switch/verify.py
python -B adb/test_return.py
python -B bench/switch/build.py --sdk "/path/to/android-sdk"
```

开发者采样器的参考 JAR SHA-256 为 `98dcdc846d459319a9a84e06e011e49f3f63e8796343383adccef2d3cb1035a1`。实机用临时调试目录和普通 shell 的 app_process 运行。测试后移除临时文件和此次新装的助手。公开复算可核对相对时间和统计，原始日志未发布。

## English

On the tested M8T V1.76 with three-button navigation, double-tapping Recents returned to the previous task without searching for its icon. A music app may resume audio. Check what is in Recents first.

For USB use, connect one unlocked M8T on Android 13 as owner user 0. Use the preview source tree, official Platform-Tools and the two commands above from Command Prompt or a POSIX shell. The first command only checks for an eligible task. Use the second only when audio is safe and the screen is idle. Test with Settings first. Replace the last argument using the table above. Only Settings was actually brought forward with the packaged script. The standard QQ Music task passed the read-only check.

The script accepts a single stopped launcher activity in a live full-screen task. It checks ownership, screen state and task visibility. The app or OS may change state between checks. No retry or cold-launch fallback. It stores no task list, sends no playback commands and changes no settings. Press Home to leave. Playback, screen state and progress are up to the app. Disconnect USB and restore your debugging preference.

Across 18 warm transitions the median time from source pause to first target presentation for Settings / Toolkit was 130.9 / 119.7 ms using a launcher intent, 131.2 / 138.2 ms using synthetic double Recents, and 97.4 / 85.6 ms using direct task focus. This excludes input and checks. The complete USB tool took about 1.41 seconds including verification. Three samples per route and target cannot predict music app speed.

A separate instrumented run recorded top DDR and CPU policy samples despite performance service errors. Four warm baselines already included the highest DDR value. The other 14 reached it within 119–219 ms of command start. Sampling used about 5% of a core. These are reported driver values, with no direct measurement of throughput or physical clock. Use the offline commands above to recompute the summaries, test the guards, or optionally build the Android sampler. Neither a JAR nor a source ZIP is a firmware update.
