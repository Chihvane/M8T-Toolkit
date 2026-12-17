# 停播后，哪个进程还在忙？

[项目首页](../README.md) · [English](#english) · [只读脚本](player_idle.py) · [匿名计数](../docs/measurements/player_idle.csv) · [离线测试](test_player_idle.py) · [检查主进程内的线程](THREADS.md)

音乐停了，应用仍可能在后台运行。先用[后台 CPU 检查](../adb/CHECK.md)找出负载较高的应用，再用这个工具观察它的主进程和其他进程。工具不会打开或关闭应用、读取曲目、发媒体指令、修改系统参数或上传记录。

## 在电脑上观察

1. 适用设备为山灵 M8T 主用户、Android 13、原厂 V1.76。电脑需要 Python 3.10+ 和 Google [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。只连接一台已授权 USB 调试的 M8T。
2. 下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)，解压后进入包含 `bench` 的目录。也可直接使用 beta.2 电脑工具包。
3. 在应用中自行停播，等下载结束，回到桌面并熄屏。保持原应用运行。第一条命令会让你按编号选择播放器，也可直接用其他示例。观察期间尽量不要操作设备。

```sh
python -B -X utf8 bench/player_idle.py
python -B -X utf8 bench/player_idle.py com.tencent.qqmusic
python -B -X utf8 bench/player_idle.py com.apple.android.music --seconds 660
python -B -X utf8 bench/player_idle.py com.aspiro.tidal --seconds 180
```

还支持 Apple Music 古典乐 `com.apple.android.music.classical`、Spotify `com.spotify.music`、山灵音乐 `com.shanling.MusicApp`、酷狗蝰蛇 `com.kugou.viper` 和 QQ 音乐简洁版 `com.tencent.freemusic`。八个包名都可选，本次实机复核使用标准版 QQ 音乐。需要时追加 `--adb "adb 的完整路径"`。结束后可关闭 USB 调试。

默认观察 240 秒，每 15 秒一次。可选 15–660 秒，取 15 的倍数。原厂等待为 10 分钟，观察 4 分钟可能看不到冻结。可随时按 Ctrl+C 停止，无需恢复设置。

## 怎么看结果

| 看到的内容 | 可以判断什么 |
| --- | --- |
| `FOREGROUND_SERVICE` 或前台服务数大于 0 | 应用还保留前台服务。此项不能判断是否有声音。 |
| `CACHED_ACTIVITY`，主进程冻结 0 | 应用进入缓存状态，采样时主进程仍然能运行。 |
| 主进程冻结 1，冻结总数 1/2 | 有一个其他进程还没冻结。分别看两组 CPU 读数。 |
| 状态变化 | 相邻采样点的状态不同。CPU 是区间平均值，可能包含冻结之前的工作。 |
| 全部冻结的采样点 | 末行给出所有进程同时冻结的采样次数。两次采样之间仍可能解冻，不能直接折算成冻结时长。 |

单核满载记作 100%，多核并行可能超过 100%。默认按主进程和同一 UID 下名称以包名加冒号开头的进程汇总。服务数来自系统记录，CPU 来自进程计数器，冻结标志来自内核。采样间隙可能发生短暂变化。USB 连接和取样本身会影响活动情况。进程消失、重建或集合变化会中断计算，等应用稳定后可重新采样。无输出时先确认主进程存在和 USB 授权有效。

## M8T V1.76 上的实测

QQ 音乐标准版 21.0.7.3，熄屏、联网、USB 供电、停止播放。先做了一次仅针对这个已停播应用的临时后台限制，随即恢复原权限。其前台服务标志随之消失，系统保留了原任务和两个进程。这个变化可能影响续播，未验证下一次播放。**公开脚本只读，不执行这些实验动作。**

![QQ 音乐四次熄屏观察。蓝色为主进程，黄色为播放进程，绿点表示该时刻两个进程都被冻结。](../docs/player-idle.svg)

| 全机缓存等待 | 观察时间 | 主进程 | 其他进程 | 单核合计 |
| --- | ---: | ---: | ---: | ---: |
| A · 120 秒 | 182.825 秒 | 51.979% | 4.961% | 56.940% |
| B · 临时 30 秒 | 200.020 秒 | 36.616% | 2.755% | 39.371% |
| C · 临时 15 秒 | 200.025 秒 | 33.286% | 2.525% | 35.811% |
| D · 恢复 120 秒 | 130.000 秒 | 46.123% | 3.546% | 49.669% |

蓝色和黄色分别是主进程和播放进程的区间均值，绿点表示该时刻两者都被冻结。浅色底块覆盖实际观察时间。图中各行从本组首次采样开始计时。

- **为什么停播后还有负载？** A 组 13 个采样点均未见内核冻结。B 组有约 25 秒两个进程的 CPU 计数同时不变。B、C 组结合系统事件估算，扣除冻结时间后主进程仍分别占单核约 48.5%、47.1%。应用恢复运行后依旧繁忙。
- **为什么有时又醒了？** B 组主进程 3 次解冻，分别在时钟广播入队后约 24、27、23 毫秒。C 组主进程 5 次解冻均在电量广播入队后约 17–28 毫秒。这些是另行核对的事件记录，只说明时间相关性。图中 5 秒或 15 秒一次的读数会漏掉短暂变化。
- **如何解读回退？** B 后已恢复过 120 秒，本页工具实测两个连续区间合计为 50.52% 和 47.73%。之后另测了一次 Android 界面隐藏通知，未见主线程持续减负。C 后立即恢复 120 秒进入 D 组。D 的首个采样点仍是冻结状态，下一点才看到解冻。这一组用于观察恢复过程。

另按[Android 13 的广播处理](https://github.com/aosp-mirror/platform_frameworks_base/blob/android-13.0.0_r1/services/core/java/com/android/server/am/BroadcastQueue.java#L947-L970)和[缓存进程处理](https://github.com/aosp-mirror/platform_frameworks_base/blob/android-13.0.0_r1/services/core/java/com/android/server/am/CachedAppOptimizer.java#L1031-L1072)做了交叉核对。为每个进程选取观察窗口内可见的广播入队时间，按时间去重。从第一条起到窗口末尾，把每段间隔超过等待值的部分相加。B 组主进程估计可冻结 49.02 秒，系统事件合计 48.90 秒。C 组估计 59.05 秒，事件合计 58.75 秒。这只检验同批记录的时间关系，无法预测另一台设备的结果。

每组只测一次。B、C 组的电量广播频次不同，USB 取样和周期性状态检查也可能改变结果。B 组期间系统还记录了两个其他缓存进程结束，事件缓冲区没有对应的崩溃或无响应记录，无法确定原因。没有验证真实播放恢复、其他应用通知或长时间使用，不能换算成续航或流畅度增幅。全机缩短等待可能影响其他应用的后台工作。随后另一次停播检查出现冻结进程被系统终止的记录。两分钟选项已撤回，请按[恢复指南](../adb/CACHE.md)检查旧设置。

[匿名计数](../docs/measurements/player_idle.csv)按各组起点归零，包含相对时间、CPU 计数和冻结标志，不含系统事件原文。A 约每 15 秒采一次，其余约每 5 秒一次。本机每秒 100 滴答，单核百分比等于滴答差乘 1000 再除以经过的毫秒数。运行 `python -B -X utf8 bench/test_player_idle.py` 复核表格，运行 `python -B -X utf8 docs/measurements/idle_plot.py` 核对图表。均无需连接设备。模拟命令测试需要 Bash 或 Git Bash。

## English

Check a stopped player's main and companion CPU usage over USB. Requires a single authorized M8T, stock V1.76, Android 13, primary user, Python 3.10+ and [Platform-Tools](https://developer.android.com/tools/releases/platform-tools). Unpack the [preview source](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip). Stop playback yourself, let downloads finish, go Home and turn off the display. Leave the player app running.

From the repository root run `python -B -X utf8 bench/player_idle.py com.tencent.qqmusic` or use another package listed above. Omit the package to choose from a menu. Add `--adb "path to adb"` if needed. The default is 240 seconds. Use `--seconds 660` to observe beyond the stock ten-minute delay. Ctrl+C stops sampling. The script makes no changes, sends no media commands and does not collect track information or upload results.

The Chinese output reports the current screen state, UID state, foreground service count, main freeze flag and frozen/total processes. CPU figures cover the preceding interval, ordered by main, other and combined, with 100% per core. Only same-UID processes named after the package or its colon-prefixed suffixes are included. A foreground service does not prove playback. A cached process can still be running. Short transitions can escape sampling. A restart or process set change ends the comparison.

The [chart](../docs/player-idle.svg) and table show four observations of standard QQ Music 21.0.7.3, screen off, online, USB powered. Before A, a temporary background restriction was lifted. The foreground flag stayed off and both processes survived. Playback recovery remains untested. The public tool performs none of these interventions.

A used the existing 120-second wait. B and C temporarily used 30 and 15 seconds respectively. We restored 120 seconds after each trial. Between B and C we also tested a UI-hidden notification. D began with two frozen processes left over from C, so it shows recovery. In B the main process thawed three times close to clock broadcasts. In C it thawed five times close to battery broadcasts. Separate event checks suggested that the main process still consumed about 47–49% of a core while unfrozen.

Two unrelated cached processes ended during B. The event buffer showed no matching crash or ANR. Their exit cause is unknown. Sampling, broadcast rates and run lengths varied. These observations cannot predict battery life or foreground performance. A later, separate observation found a freezer-related termination. The two-minute preset was [retired](../adb/CACHE.md#english).

Run `python -B -X utf8 bench/test_player_idle.py` offline to verify the [relative counters](../docs/measurements/player_idle.csv) and CPU figures. Run `python -B -X utf8 docs/measurements/idle_plot.py` to check the SVG. The synthetic shell test requires Bash or Git Bash. These scripts ship in the beta.2 desktop ZIP.
