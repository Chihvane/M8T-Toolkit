# 应用打开慢，先查哪一步

[项目首页](../README.md) · [English](#english) · [多应用测量](../docs/SYSTEM.md) · [只读脚本](launch_history.py)

**只想知道刚才那次启动发生了什么？** 这个工具读取 Android 已有的首次显示记录，无需再次打开应用。QQ 音乐、Apple Music、TIDAL、Spotify、山灵音乐和系统设置等均可单独查询。不会安装应用、切换页面、触发续播、清日志或改参数。

## 在电脑上查看

1. 使用主用户、Android 13、原厂 V1.76 的 M8T。电脑需要 Python 3.10+ 和 Google [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。只连接这一台已授权 USB 调试的播放器。
2. 下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)，在电脑解压，进入包含 `bench` 的目录。该功能在分支源码中，旧版工具包没有这个脚本。
3. 运行下面第一条命令，从菜单按编号选择应用。也可单独运行其他任意一条命令，直接查询对应应用。必要时在命令末尾追加 `--adb "adb 的完整路径"`。结束后可关闭 USB 调试。

```sh
python -B -X utf8 bench/launch_history.py
python -B -X utf8 bench/launch_history.py com.tencent.qqmusic
python -B -X utf8 bench/launch_history.py com.apple.android.music
python -B -X utf8 bench/launch_history.py com.aspiro.tidal
python -B -X utf8 bench/launch_history.py com.spotify.music
python -B -X utf8 bench/launch_history.py com.shanling.MusicApp
python -B -X utf8 bench/launch_history.py com.android.settings
```

## 怎么读

| 输出 | 含义 | 接下来怎么查 |
| --- | --- | --- |
| 页面首次显示 ms | Android 报告一个 Activity 首次显示所用的时间。同一应用可能包含多个页面 | 尽量比较同一个入口。不要把页面启动耗时当成单帧的绘制耗时 |
| 有 | 显示时间窗内，观察到一次同包主进程的活动启动事件以及对应的进程绑定事件 | 若这种记录明显更慢，先查应用是否常被重启。事件间隔不等于创建进程所花的时间 |
| 未确认 | 缺少可唯一匹配的事件，或窗口重叠、发生其他进程启动等 | 不能判为热启动。已有任务切回可能没有新的显示记录 |
| 已经显示但仍卡 | 启动记录到首次显示为止 | 在耳机音响安全时，用 [20 秒页面观察](../docs/SYSTEM.md) 查后续卡顿。停播后仍发热则用[后台负载自查](../adb/CHECK.md) |

没有记录时，日志可能已轮转、受限或格式不兼容。近期最多显示 12 条，其中匹配到主进程事件至少 3 条才给出中位数。页面和应用版本可能不同，该数值仅作线索。有关首次显示与完整可用的区别，见 [Android 启动指标](https://developer.android.com/topic/performance/issues/launch-time)。

## 范围和隐私

脚本核对机型、固件和前台用户。播放器本地的过滤器只取当前系统服务记录的三个事件标签 `am_proc_start`、`am_proc_bound`、`wm_activity_launch_time`，匹配用户 0 和指定应用。电脑收到最多 240 项相对时间、事件类型、本轮临时编号或耗时。不会输出原始行、活动名、实际进程号和绝对时间。结果含所选应用名称，分享前请自行核对。

匹配使用同包时间窗，主进程名称需要与包名完全相同。匹配不能证明事件来自同一个页面，也无法确认冷启动、完整可用时间、网络缓冲或音频中断。时间戳回退或输入异常时拒绝计算。ADB 可能在电脑上启动服务或生成调试密钥。

## 这台 M8T 上，预先创建进程能快多少

在 V1.76 上用系统设置和社区助手 1.2.0-beta.1 实测 [Android 进程预创建池（USAP）](https://source.android.com/docs/core/runtime/zygote?hl=en)。下表使用独立的受控冷启动计时。上面的只读脚本不操作进程池。

| 应用 | 关闭前段，3 次 | 启用，6 次 | 恢复后，3 次 | 关闭合并 → 启用，中位数 |
| --- | --- | --- | --- | --- |
| 系统设置 | 549、557、547 | 528、515、528、532、547、530 | 542、541、518 | 544.5 → 529（-15.5 ms，-2.8%） |
| M8T Toolkit | 294、305、314 | 287、300、289、302、311、296 | 313、311、342 | 312 → 298（-14 ms，-4.5%） |

只读工具在同一轮找到了系统设置 15 条、助手 13 条首次显示记录，包含预热与开关转换，耗时与对应的启动回执逐条一致。两者均来自 Android 的启动计时，不能视作独立的外部测量。

表中单位为毫秒。每轮从桌面发出启动器意图，目标进程事先不存在，用 `am start -W` 核对 `COLD` 和 `TotalTime`。两款应用交替先后。排除各自首次预热，以及开启、关闭时触发策略刷新的两次设置启动。命中要求启动前进程池内的进程号和内核启动时刻均与启动后的进程相同。启用组命中 12/12，关闭组 0/12。所有正式计时均列入表内。

两次前置检查都遇到了相同的问题。尝试限制每池 3 个进程，初次填充后仍有 19 个待用进程，两次均中止并恢复。正式计时只切换启用状态，容量没有显式覆盖。启用后先看到主池 2、副池 3，随后主池补至 10。之前的上限可能滞后生效。这里比较的是实际启用和关闭时的表现，无法区分不同容量的效果。

这是单机顺序试验，每组样本有限，缓存、后台工作和时间漂移都可能影响结果。**不建议仅凭这个差异常开进程池。** 无法据此推算音乐应用可用时间、已有任务回切、续航或启动后十几秒的卡顿。已撤销两项覆盖、复查进程池为空并卸载测试助手。

## English

Use this read-only check after a slow app launch. It looks up recent Activity first displays without opening the app or changing settings. It cannot measure time to full interactivity, playback interruptions or stutter after the first display.

Download the [preview source ZIP](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip) and extract it on a computer. Use Python 3.10+, trusted [Platform-Tools](https://developer.android.com/tools/releases/platform-tools) and one USB-authorized M8T running stock V1.76, Android 13, owner user. Run the first command above for a numbered app menu or use a package name directly. Run from the source root. Use `--help` for the package list or add `--adb "path to adb"`. You can turn USB debugging off afterwards.

The Chinese table shows the newest 12 displays, their elapsed milliseconds, whether a main process start and bind were observed in the same window, and the interval between the two events. **有** means an activity-related start and a matching bind were observed. **未确认** means the association could not be established. Missing events do not prove a warm or hot start. Reopening an existing task may leave no display event. The interval cannot measure fork time. A median appears for three or more matches in the table, potentially across different pages or versions. Compare like entry points. For stutter after launch, try the [20-second observation](../docs/SYSTEM.md#english) after making audio output safe.

The player filters three system event tags for the requested package and user. At most 240 event summaries reach the computer with relative time, type and a per-read index or duration. No raw lines, component names, actual PIDs or absolute timestamps are returned. The selected app name is visible in your report. Truncation, overlapping windows and restricted logs can prevent matches. A time association alone cannot confirm a cold start or link two events to the same Activity. ADB may start a service or create keys on the computer.

### Controlled cold starts on one player

The table above lists every measured `am start -W` cold-start `TotalTime` in milliseconds, in order within each group. Columns show the app, three starts with the pool off, six enabled, three after recovery, then the pooled off and enabled medians. Both apps started from Home. The first warm-up for each app and two Settings launches used for policy transitions are excluded. In 12 of 12 enabled launches and none of 12 controls, the PID and kernel start time matched a pre-existing pool member.

Including warm-ups and transitions, the reader returned matching durations for all 15 Settings launches and 13 helper launches. Both timing sources use Android's launch accounting.

Two earlier capacity checks were stopped and restored when 19 processes remained despite requesting a limit of three per pool. With the size override removed, the primary and secondary pools initially had two and three spare processes, then the primary reached ten. A delayed size change is possible. The experiment cannot isolate the effect of pool size. Both overrides were removed, the pools were confirmed empty and the helper was uninstalled.

This small single-player comparison cannot establish gains for media apps, returning to a running task, playback, battery life or responsiveness after launch. The reader does not change any system setting. We do not recommend leaving USAP enabled based on these results.
