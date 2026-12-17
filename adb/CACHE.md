# 缓存进程冻结等待时间 · Cached app freezer

[系统与应用](../docs/SYSTEM.md) · [脚本](cache.sh) · [模拟测试](test_cache.py) · [English](#english)

**实验选项，作用于全机。** 当一个应用退到后台、没有播放，却仍在消耗 CPU，先确认 Android 已把它放入缓存。这里的缓存指保留在内存中的进程。脚本不清文件、不退出应用、不关闭网络、不改音频策略，也不保证所有缓存进程必定被冻结。

Android 13 在进程符合条件后才安排冻结。退到桌面时，它可能仍是最近使用的应用（`LAST_ACTIVITY`），也可能保有前台服务（`FOREGROUND_SERVICE`）。缩短等待对这两类进程未必生效，也不能解决前台启动阶段的卡顿。已排队的定时器可能仍然使用旧值。

> [!WARNING]
> 应用若依赖缓存状态下持续执行，后台同步、下载、消息或恢复页面可能异常。先结束播放、安装和下载等任务。依赖实时通知或后台任务时请保留原设置。一次成功切回无法覆盖所有应用、播放链路和续航场景。

## 单机观察

M8T V1.76 上，Apple Music Classical 3.0.2 停播后离开前台，短暂使用其他应用再回到桌面并熄屏。确认主进程保持不变，观察内核 `cgroup.events`、主线程 `schedstat`、进程 CPU 滴答和系统缓存状态。[匿名计数](../docs/measurements/cache.csv)可用 `python docs/measurements/system.py` 复算。

| 运行设置 | 有效观察段 | 主线程占用，单核为 100% |
| --- | --- | ---: |
| 原厂 10 分钟，未冻结 | 后台第 2 分 47 秒至第 5 分 21 秒附近，连续约 154 秒 | 28.90% |
| 等待 2 分钟，未冻结 | 开始观察后的 0–117 秒 | 27.42% |
| 等待 2 分钟，已冻结 | 约第 119–151 秒，进程 CPU 滴答保持不变 | 0.00% |

每段时间从该组首次采样算起。第二组开始时已进入缓存，所以首次记录冻结的相对时刻略小于 120 秒。空白栏表示没有采集，跨越冻结的区间不计入两侧均值。原设置下两次切回的系统 WaitTime 为 277、218 ms，冻结后为 261 ms。三次均为同一进程，切回后恢复前台，没有自动播放。各组样本量很小，无法据此推算续航、整机速度或通知可靠性。

两轮未完成的尝试均已撤回并核实原值。第一次应用仍是上一个活动，第二次系统正常启动了后台作业。待作业结束才获得表中两分钟策略的完整记录。请勿主动结束系统服务来制造冻结。

切回后再次离开，使用工具包内的只读观察脚本复查。再次出现冻结，后续三个完整的 15 秒采样区间里，主进程与主线程占用都为 0%。第二次观察在进程进入缓存后才开始，不能用工具启动到冻结的间隔倒推系统等待值。

## 检查和恢复

只支持 Shanling M8T、原厂 1.76、Android 13、主用户和普通 USB 调试 shell。电脑仅接一台已授权的播放器。使用可信 [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。从解压后的工具包根目录运行，Windows 用 **cmd.exe**，macOS / Linux 用终端。

Windows 预览版可在 PowerShell 中直接使用 `.\Run-M8T.cmd cache-check`、`.\Run-M8T.cmd cache-early`、`.\Run-M8T.cmd cache-restore` 对应以下三步。只想查看状态时停在第一步。

1. 默认只读。确认显示 `Stock 600000 ms`，没有恢复标记或锁。记下原值和日期。

   ```sh
   adb -d shell -T sh -s -- check < adb/cache.sh
   ```

2. 仅当愿意承担上述影响时，显式请求两分钟等待。脚本只接受原先没有同名覆盖值、系统已启用冻结且实际等待为十分钟的设备。不接受自定义数值。写入后检查 Android 运行时是否已实际采用该值。

   ```sh
   adb -d shell -T sh -s -- early < adb/cache.sh
   ```

3. 不需要、体验变差或准备升级固件时执行恢复。脚本只撤销本次覆盖值，保留其他设置。恢复后重新检查，应看到 `Stock 600000 ms` 且不再有标记。关闭 USB 调试不会自动恢复。

   ```sh
   adb -d shell -T sh -s -- restore < adb/cache.sh
   adb -d shell -T sh -s -- check < adb/cache.sh
   ```

### 如何确认降负载

先正常使用目标应用，停播并离开目标页面。可以短暂打开系统设置再回桌面，避免播放器处于「上一个应用」状态。按相同方式重复对照。使用 Python 3.10+ 和 ADB，按需附加 `--adb "adb 完整路径"`。

```sh
python -B -X utf8 bench/cache_window.py com.apple.android.music.classical --seconds 165
```

观察工具只读，不会打开、退出或强行冻结应用。默认每 15 秒报告一次，原设置下可使用 `--seconds 660`。如未运行目标进程，脚本会停止。进程与主线程占用均以单核为 100%。进程一列只含主进程，不含其他播放服务。跨越冻结时刻的区间仍含部分活跃时间，应检查下一完整区间及再次打开后的行为。`frozen 1` 是采样时的内核状态。后台作业或媒体服务可能让应用暂不具备冻结条件。使用 USB 调试本身会产生负载。

### 遇到异常

- 使用 `activity_manager_native_boot` 中唯一的 `freeze_debounce_timeout`，不更改 `use_freezer` 或配置同步。原值是**未设置**，原运行值为 600000 ms。恢复时删除本脚本添加的 120000 ms 覆盖项，不能用写入 600000 代替删除。厂商同步或系统更新可能改变该值。
- 恢复标记是设备上的空目录 `/data/local/tmp/m8t-cache-v1-absent-600000`，锁是 `/data/local/tmp/m8t-cache-v1-lock`。脚本检查目录类型、所有者和权限。中断后先检查同机状态，确认没有并发操作，禁止递归删除。确认锁是本次中断留下、权限为 700、所有者为 shell 且为空时，才可使用 `adb -d shell rmdir /data/local/tmp/m8t-cache-v1-lock` 后再执行恢复。
- 若临时目录已被清理，只有在自己的记录确认原值未设置、同一台 1.76 设备、当前值仍是本次写入的 120000、没有他人改动且确需撤销时，才可手动运行 `adb -d shell device_config delete activity_manager_native_boot freeze_debounce_timeout`。随后用 `check` 核实。其他值、未知来源、系统升级或不确定的状态请停止写入。不要重置整个命名空间。
- 仅靠前后快照无法排除并发修改、服务重启、调试断连或未被系统报告的活动。自动恢复只在命令仍能执行时有效。卸载助手 APK 不会改动此策略。

[Android 缓存冻结说明](https://source.android.com/docs/core/perf/cached-apps-freezer) · [Android 13 参考实现](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android13-release/services/core/java/com/android/server/am/CachedAppOptimizer.java)

## English

On one M8T, the main thread of Apple Music Classical 3.0.2 consumed 28.90% of one core during 154 seconds of cached observation with the stock delay. In a separate run it used 27.42% before freezing and 0% during 32 seconds of confirmed suspension. Process CPU ticks stayed flat. Returning to that same process took 261 ms, compared with two baseline returns of 218 and 277 ms. Two earlier attempts were rolled back when the app was still the previous activity or temporarily ran a background job. No battery life or general speed gain can be inferred. [Anonymous counters](../docs/measurements/cache.csv).

To observe a running player without waking it, use the Python 3.10+ command above. The observer reports the UID state, process freeze flag and one-core CPU percentages for the main process and main thread every 15 seconds. Other service processes are excluded. Compare full intervals after a transition. Check that the app resumes normally. For a longer stock observation use `--seconds 660`.

Optional, system-wide experiment for stock M8T 1.76, Android 13, user 0 and standard ADB shell only. It shortens the delay before eligible cached processes can freeze. It does not clear storage or kill apps. Time spent in the previous-activity or foreground-service state may not count. Existing timers can retain the previous value. This cannot directly accelerate foreground launches.

**Background work, notifications and resuming apps could be affected.** Finish playback and other tasks first. Use the commands above from the toolkit root in cmd.exe or a POSIX shell with one trusted USB device. Default `check` only reads. Record the original state. Opt-in `early` requires an absent override, an enabled freezer and an effective 600000 ms delay. It sets only `freeze_debounce_timeout` to 120000 ms and checks the live value. Run `restore` before a firmware update or if anything regresses. Verify the stock value with `check`. Disconnecting USB or removing the APK does not undo the change.

Recovery removes this override and verifies the original effective delay. A device-side empty marker records the expected stock origin. An interrupted command, concurrent changes or missing temporary files can prevent automatic recovery. Only remove a stale, empty shell-owned lock after confirming no operation is running. If the marker disappeared, only delete the individual key above when your own records establish an absent original, an unchanged firmware and the same 120000 ms override. Never reset the namespace. Do not overwrite unexpected settings. No universal speed or battery improvement has been measured.
