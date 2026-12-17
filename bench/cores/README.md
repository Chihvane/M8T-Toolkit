# M8T Frame Lab · 主线程与大核

[English](#english) · [下载签名 APK](https://github.com/Chihvane/M8T-Toolkit/releases/tag/framelab-v0.2.0) · [应用实测](../README.md) · [系统调校与恢复](../../docs/SYSTEM.md)

**需要解决日常卡顿？** 先用[启动记录](../LAUNCH.md)区分应用启动慢和回切慢，停播后仍发热可查[后台 CPU](../IDLE.md)。Frame Lab 用相同的模拟负载检查改变线程可用的 CPU 能否减少超时帧。

在一台 M8T 上，主线程限用大核能缩短固定计算。四轮对照中，默认组也仅有 1 帧超时。再用发布包复测，限用大核后反而多了 1 帧超时。**保留系统默认调度。** 本项目没有给其他应用强制分配 CPU。

## 在播放器上复测

1. 核对下方 SHA-256，在山灵 M8T、Android 13、固件 V1.76 的文件管理器里打开签名 APK。无需电脑、Root 或 USB 调试。若临时允许某来源安装应用，装完可撤回。
2. 停播，等下载结束、机身冷却。打开应用只显示说明。点一次「开始测试」才会运行，约 12 秒，CPU 负载较高。按返回可中止。出现温控或省电提示时请稍后再试。
3. 先看「超时」和「长间隔」，再看帧耗时 P95 和计算中位数。每组要匹配 48 帧。一次运行内四组全部有效才会切换下轮顺序。两次开始至少间隔 120 秒，机身仍热就继续等。想比较时请记录全部四轮。
4. 结果仅在当前界面显示。卸载 **M8T Frame Lab** 即可移除该应用和本地偏好。助手和音乐应用均可保留。不要将 APK 或 JAR 交给系统升级程序。

应用没有声明权限，使用虚构的列表绘制内容。只对自身独立测试进程设置线程可用的 CPU，正常结束会回读主线程已恢复。取消时尝试恢复，若恢复调用失败则退出独立测试进程。实机在 D 组按返回时未能确认恢复，已验证该测试进程退出，主界面保留原轮次。仅在应用内持久化轮次和冷却计时，系统日志可能短时保留本程序的性能计数。请勿公开原始日志。

## 同机数据

[四轮原型实测](load.csv) · [成品单轮复测](acceptance.csv) · [早期轻负载](light.csv) · [复算代码](verify.py)

| 模式 | 主线程 / 4 个工作线程 | 固定计算中位 ms | 帧耗时 P95 ms | 超时帧 | 长间隔 | 工作任务/秒 | 成品单轮超时帧 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A 默认 | 0–7 / 0–7 | 9.716 | 21.546 | 1/192 | 1 | 20,088 | 1/48 |
| B 工作线程避开 7 | 0–7 / 0–6 | 5.547 | 13.994 | 0/192 | 0 | 17,936 | 2/48 |
| C 主线程限用大核 | 4–7 / 0–7 | 5.566 | 13.899 | 0/192 | 0 | 18,737 | 2/48 |
| D 两项合用 | 4–7 / 0–6 | 5.552 | 13.862 | 0/192 | 1 | 17,932 | 1/48 |

除了最后一列，数值均来自四轮原型实验。计算、P95 和吞吐量取四组各自统计量的中位数，帧数和长间隔按总数统计。C 相比 A，固定计算缩短约 43%，工作线程吞吐量也少了约 6.7%。主线程整组可运行等待时间中位数由 19.2 增至 127.8 ms。成品单轮 A/C 的计算约 9.60/5.56 ms，帧耗时 P95 约 28.00/21.51 ms。B 的计算约 9.75 ms，未复现四轮中的低值。没有测到真实音乐应用的提速、音频中断率、续航或长时温控效果。

<details>
<summary>测量口径和局限</summary>

- 原型在 USB 供电下分四次启动，按 `ABDC → BCAD → CDBA → DACB` 轮换，组间仅改变测试线程安排。每轮开始前另用外部读数等待降温。先导试跑提前停止，未并入四轮。成品会检查 Android 温控状态、播放和省电状态，无法复现外部脚本对机身温度的额外检查。
- 每组先跑 10 帧，再记录 48 次回调。每帧主线程进行 1,851,906 次整数混合运算。四个并发工作线程每完成一次 65,536 次混合运算就记一项任务。CPU 范围是允许集合，不保证独占或实际启用某个核。B 只改变四个工作线程。
- 以回调时间对齐 [Android FrameMetrics](https://developer.android.com/reference/android/view/FrameMetrics#DEADLINE) 的 `VSYNC_TIMESTAMP`。`TOTAL_DURATION > DEADLINE` 记作超时。P95 按匹配帧从小到大取第 ⌈0.95 × n⌉ 项。回调进入时刻相邻差值大于 25 ms 另计一次长间隔，两者允许重叠。P95 不是每秒帧数。
- `frame*`、`gap*`、`cpu50`、`work*`、`span`、`runtime`、`queued`、`elapsed` 均为纳秒，`gaps25` 为次数。`work50` 是固定计算的墙钟耗时中位数，`cpu50` 是线程 CPU 时间中位数。`queued` 来自主线程 schedstat，包含热身及收尾等待期。`little/big` 是两组 time_in_state 计数差。`jobs/elapsed` 换算为每秒吞吐，含热身。`window/wlate` 用首末时间戳间的帧数和超时数复核匹配结果。
- `light.csv` 来自旧原型。单次启动内跑 16 组，每组预热 15 帧再测 90 帧，固定计算为 925,953 次。B/D 改的是工作线程 nice 值 0 → 10，B 有 1 帧未匹配。A 和 C 各 360 帧均无超时。请分开解读。

</details>

## 启动时有几个大核活跃

[8 次系统设置启动](launch.csv) · [324 个采样点](cores.csv) · [只读 DEX 源码](CoreWindow.java)

普通调试权限下，用独立程序每 25 ms 读取一次 CPU 4 所在簇的 `active_cpus` 和 `need_cpus`，每次 81 个点。四次有采样的冷启动都观察到 2 → 4 → 2 → 4。首次观察到 4 个活跃大核在命令标记后 116–177 ms。以首显时刻减去 Android 报告的启动耗时来估算起点，约为 36–86 ms。以两种起点分别统计前 400 ms，四核活跃占 28/64 和 41/64 个采样点。采样之间的切换时刻未知。

有采样和无采样各四次，启动均值分别 538.25 和 538.00 ms。采样主线程每两秒消耗 38.2–40.8 ms CPU，未计入虚拟机启动、预读和输出。轮次间距不同，采样本身也可能影响调度。没有记录每条线程实际在哪个核上运行，无法判定厂商错误限制了第三方应用。

## English

[Get the signed APK](https://github.com/Chihvane/M8T-Toolkit/releases/tag/framelab-v0.2.0) · [Real app checks](../../docs/SYSTEM.md#english) · [Launch history](../LAUNCH.md#english) · [Idle CPU](../IDLE.md#english)

**Keep the default system scheduling policy.** This optional APK measures a synthetic foreground list under CPU load. It changes only its own threads. On one M8T, restricting the UI thread to big cores shortened a fixed calculation by about 43% while worker throughput fell 6.7%. Four prototype runs yielded one fewer missed deadline across 192 frames per mode. In a separate run of the signed APK, the same comparison went from one to two misses in 48 frames. These results cannot establish a speedup in streaming apps.

### Run and remove

1. Verify the download below. Open the signed APK in the file manager on a Shanling M8T running Android 13, V1.76. Restore any temporary installation permission afterwards. The APK works offline without root or USB debugging.
2. Stop playback and downloads and let the unit cool. Launching the app shows instructions. Tap **Start test** for about 12 seconds of high CPU load. Back cancels. If a thermal or power guard activates, wait and retry later.
3. Read missed deadlines and long gaps first. Compare P95 frame duration and median work time afterwards. Record four complete runs, at least 120 seconds between starts. Wait longer if still warm. Only a fully matched run advances the test order.
4. Uninstall **M8T Frame Lab** to remove the app and local preferences. Keep the companion and players installed. Neither the APK nor the separate DEX JAR belongs in the system updater.

No permissions are requested. Preferences hold only the next order and cooldown start. Android logs can temporarily contain synthetic metrics. Keep raw logs private. The private benchmark process verifies restoration after each stage. On cancellation, failure to restore the thread mask causes that test process to exit. Back during mode D exercised this fallback on the reference device. The dashboard retained the original order.

### Evidence and limits

| Mode | UI / four workers | Work median, ms | Frame P95, ms | Late | Gaps over 25 ms | Jobs/s | Separate APK run, late |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A default | 0–7 / 0–7 | 9.716 | 21.546 | 1/192 | 1 | 20,088 | 1/48 |
| B workers avoid CPU 7 | 0–7 / 0–6 | 5.547 | 13.994 | 0/192 | 0 | 17,936 | 2/48 |
| C UI on big cores | 4–7 / 0–7 | 5.566 | 13.899 | 0/192 | 0 | 18,737 | 2/48 |
| D combined | 4–7 / 0–6 | 5.552 | 13.862 | 0/192 | 1 | 17,932 | 1/48 |

- [Prototype](load.csv) ran four cooled, USB-powered blocks in order `ABDC, BCAD, CDBA, DACB`. Stopped pilots are excluded. Each stage uses 10 warmup frames, 48 measured callbacks, 1,851,906 integer mixing iterations per frame and four workers doing 65,536 iterations per job. Allowed CPU masks never reserve a core. The [signed build](acceptance.csv) was checked separately with one ABDC block. Its B work time reached 9.75 ms. Thermal status checks in the app cannot reproduce the extra external sensor guard used in the lab.
- Timing and throughput columns are medians of stage statistics. Counts are sums. Match callback timestamps to [FrameMetrics](https://developer.android.com/reference/android/view/FrameMetrics#DEADLINE) VSYNC timestamps. Count `TOTAL_DURATION > DEADLINE` as late. P95 uses the nearest rank. Gaps count consecutive callback entries over 25 ms apart and can overlap late frames.
- Times in the frame CSVs use ns. `work50` measures elapsed work, `cpu50` thread CPU time. `queued` covers the entire main-thread stage including warmup and the collection tail. It rose from 19.2 to 127.8 ms for A versus C. `little/big` are time-in-state tick deltas. Jobs/s includes warmup. `window/wlate` cross-check the matched frame count and late total inside the timestamp window.
- The earlier [light workload](light.csv) ran 16 stages in one process at 925,953 iterations, with 15 warmup and 90 measured callbacks. B and D changed worker nice from 0 to 10 instead of changing worker affinity. One B frame was unmatched. A and C each had zero misses in 360 frames.
- [Settings launches](launch.csv) paired with [core samples](cores.csv) averaged 538.25 ms with sampling and 538.00 ms without, four starts each. The separate [observer](CoreWindow.java) reads CPU 4 cluster active and requested counts every 25 ms for two seconds. All four traces showed 2 → 4 → 2 → 4 active big cores. First observation of four was 116–177 ms after the command marker, or about 36–86 ms after the estimated start (display minus total). The first 400 ms contained 28/64 versus 41/64 four-core observations depending on the origin. Observer thread cost was 38.2–40.8 ms per two seconds, excluding VM startup, initial reads and output. Spacing varied and monitoring can influence scheduling. No per-thread placement or firmware defect is established.

## 校验和构建 · Verify and build

| 文件 / Identity | SHA-256 |
| --- | --- |
| `M8T-Frame-Lab-0.2.0.apk` | `a4a9c30b7490f2d0eb39458ba1d7ccbeb8424053f7646c2521fea5671af8572b` |
| 签名证书 / Frame Lab certificate | `1714d5404e6aee7fd4d2bad784466ac84c2b5fd43afea7797c9f2d8688bed1a7` |

从仓库根目录用 Python 3.10+ 离线复算。构建另需 JDK 17 或 21、Android SDK Platform 33、Build Tools 34.0.0，并设置 `ANDROID_HOME` 或传入 `--sdk`。默认输出未签名 APK 和独立开发用 `CoreWindow.jar`。构建、复算均不连接设备。

Run from the repository root using Python 3.10+. Building also requires JDK 17 or 21, SDK Platform 33 and Build Tools 34.0.0. Set `ANDROID_HOME` or supply `--sdk`. Default outputs are an unsigned APK and a separate developer-only DEX JAR. No command below connects to a device.

```sh
python -B bench/cores/verify.py
python -B bench/test_cores.py
python -B bench/cores/build.py --output bench/cores/dist
```

自行签名时使用自己的 PKCS12 和私有环境变量 `FRAME_LAB_PASS`，添加 `--keystore <path> --alias <alias>`，选一个新的输出目录。勿提交密钥或密码。自签版签名与社区下载不同。

To sign locally, use your own PKCS12 with `FRAME_LAB_PASS` in your private environment, add `--keystore <path> --alias <alias>` and select a fresh output directory. Keep passwords and keys outside Git. Your signature will differ from the download.
