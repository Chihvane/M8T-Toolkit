# 停播后，主进程里的哪些线程还在忙？

[项目首页](../README.md) · [English](#english) · [多应用脚本](multi.py) · [单应用脚本](thread_load.py) · [离线测试](test_thread_load.py) · [开发者对照实验](timers/SLACK.md)

**适合这样的情况**　已经停播并回到桌面，机器仍然发热，或者切到下一款播放器后感觉不够流畅。先用[进程检查](IDLE.md)分清主进程和单独的播放服务。主进程持续繁忙时，再用这个脚本把主线程和频繁获调度的其他线程分开。

## 约 30 秒的检查

1. 山灵 M8T 原厂 V1.76、Android 13、主用户。电脑安装 Python 3.10+ 和 Google [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)，解压后进入含 `bench` 的目录。现有发行版的 ZIP 不含此脚本。
2. 仅接一台已授权 USB 调试的 M8T。自行停播，等下载结束，按 Home 保留原任务并熄屏。脚本只检查采样时的熄屏状态，不读播放内容，也不能确认是否有声音。
3. 任选一行。第一行按编号选应用。采样期间保持设备空闲。可按 Ctrl+C 结束。检查完可关闭 USB 调试。

```sh
python -B -X utf8 bench/thread_load.py
python -B -X utf8 bench/thread_load.py com.tencent.qqmusic
python -B -X utf8 bench/thread_load.py com.apple.android.music
python -B -X utf8 bench/thread_load.py com.aspiro.tidal
```

也支持 Apple Music 古典乐、Spotify、山灵音乐、酷狗蝰蛇和 QQ 音乐简洁版。需要时追加 `--adb "adb 的完整路径"`。脚本无需 root，不会安装应用、触发播放、打开或关闭应用、改变设置或上传结果。线程名称在设备上过滤，进程和线程编号用于电脑本地比对，正常输出只含汇总。

## 一次检查多款播放器

完成上方前两步后，在源码根目录运行以下命令。仅预览分支提供，需要 Python 3.10+ 和已授权的 ADB。

```sh
python -B -X utf8 bench/multi.py
```

[多应用脚本](multi.py)在设备上用固定包名检查八款应用。只对正在运行的主进程交错读取三次计数，按每个应用的设备时钟分别计算。使用多个应用时，首尾读数不会在同一瞬间取得。任一组身份或计数异常、某次检查发现亮屏、受测进程集合变化，均放弃整轮。不读取歌曲或应用界面，不启动其他播放器。未显示某个应用不能用于判断安装状态、独立服务或功耗。要查看独立服务，请用[进程检查](IDLE.md)。

实机这一轮只检测到 QQ 音乐标准版的主进程。约 30.93 秒内占单核 45.37%，其中主线程占 13.33%，15 条持续高频的其他线程合计 22.87%。使用独立 USB 通道运行相同的读取和计算逻辑。八款主进程并存的情况只做了[离线测试](test_multi.py)。[此前的调用栈证据和隔离对照](timers/PULSE.md)涉及不同进程时段。

## 如何处理结果

| 观察 | 建议 |
| --- | --- |
| 主线程占用高 | 在同一个应用的不同页面分别停留，再按 Home 熄屏复测。对比同样时长，记录哪个页面离开后负担较小。 |
| 多条其他线程持续接近每秒 100 次，合计 CPU 也高 | 记录应用版本和读数。短时切回优先保留原任务。长时间不用时，确认无播放、下载和待保存进度后，可自行从应用内退出，再测其他应用。下次可能需要冷启动。 |
| 主进程很轻，设备仍热 | 用[后台 CPU 检查](../adb/CHECK.md)排查其他进程。检查主进程不会覆盖独立播放服务。 |
| 没有匹配线程 | 只能说明没有线程在两个区间都落入选定频段。卡顿发生在前台时请另看[滑动测量](SCROLL.md)和[启动记录](LAUNCH.md)。 |

不要为了降低这项读数强制冻结播放器、限制所有后台任务或批量修改计时容差。[冻结时的进程重启](../adb/CACHE.md)和[延迟任务的代价](timers/SLACK.md)均有单机实测。

## 单台 M8T 的实测

QQ 音乐标准版 21.0.7.3，USB 供电，联网，已停播且熄屏。此前曾向主进程发送一次 Android 后台内存回收通知。设备上的只读脚本通过单独的 USB 通道调用，测了约 29.97 秒。其余七款完成离线选择测试，未逐一启动复测。

| 范围 | 单核平均占用 | 每秒获调度 |
| --- | ---: | ---: |
| 主进程合计，不含独立播放服务 | 49.05% | — |
| 其中，主线程 | 13.49% | 80.3 |
| 其中，两段都符合频段的 15 条其他线程 | 22.33% | 1,468.7 |

三次快照各有 299、305、316 条线程。除主线程外，297 条在两段都可比对。表中分项已经包含在主进程合计里。另一次跨 12,374 秒的独立检查只跟踪起点已选定、结束时身份相同的 13 个线程，合计获调度约 1,562 万次，平均占用单核 18.29%。两次选择规则和时间不同，不能用 13 和 15 推断新增了两个线程。长区间包含其他测试，不能视为全程静置。

### 测量边界

在第 0、15、30 秒左右检查用户、进程、创建时间与屏幕状态。CPU 按一个核 100% 折算，来自主进程计时和每个线程的调度运行时间。按启动后时间的采样中点计算分母。要求两段间隔各 10–20 秒，每次计数读取不超过 2 秒。重新启动、时钟异常或读取不全会停止，短命线程可能被略去。分批取样存在时间偏差。选取在两个区间都达到每秒 90–110 次调度的非主线程，只用于发现接近 10 ms 的重复节奏。调度次数与定时器触发次数、设备从深睡醒来的次数和显示帧数均不能等同。数据无法单独确定线程实现、功耗或前台长帧的成因。

## English

For an overlapping scan, run `python -B -X utf8 bench/multi.py` from the preview branch root after the setup below. It checks eight fixed player names, samples running main processes only, and rejects incomplete scans or changes in the observed process set. Screen state is checked at sample boundaries. Only QQ Music was active in this field run. Eight simultaneous players were exercised with offline fixtures. [Periodic worker tests](timers/PULSE.md#english) are separate.

Use [thread_load.py](thread_load.py) from the preview branch on one USB-authorized Shanling M8T, stock V1.76, Android 13, primary user. Install Python 3.10+ and Platform-Tools. Pause playback, finish downloads, press Home and turn off the display. Use the first command above to select one of eight supported music apps. The player must already be running. The script checks the screen at sample boundaries and does not determine playback state. It changes no device settings and sends no data to a server.

The three snapshots span about 30 seconds. The tool checks process and thread birth times and counts non-main threads dispatched 90–110 times per second in **both** intervals. One core equals 100%. Main-thread and selected-worker CPU are parts of the main process total. Separate playback services are excluded. Compare different departure pages if the UI thread stays busy. Check [other processes](IDLE.md#english) if the main process is quiet.

One stopped QQ Music session showed 49.05% of a core in its main process. The UI thread accounted for 13.49 percentage points and 15 selected workers for 22.33. The on-device check used a separate USB transport after an earlier memory-trim experiment. Other players had offline selection tests only. This pattern does not establish a timer implementation, playback fault, power draw or a reason for foreground stalls. See the [separate Android experiment](timers/SLACK.md#english) before changing app code.
