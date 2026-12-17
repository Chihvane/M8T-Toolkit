# 恢复原厂缓存进程策略 · Restore the stock freeze delay

[工具包首页](../README.md) · [脚本](cache.sh) · [离线测试](test_cache.py) · [English](#english)

> [!WARNING]
> **beta.2 已撤回提前冻结。** 旧版电脑包仍可能执行 `cache-early`。只用过助手 APK、只做过检查或只改过动画的用户无需恢复此项。更新或卸载 APK、拔下 USB 和恢复动画都不会撤销此系统覆盖。

## 旧版用户怎样恢复

使用曾执行过 `cache-early` 的原机和可信电脑。要求山灵 M8T、原固件 1.76、Android 13、主用户、普通 USB 调试权限。只连一台播放器，等播放、下载、安装结束。先在原固件恢复，再考虑系统更新。恢复期间请勿同时使用其他调校工具。

解压 [beta.2 电脑包](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.2)，按[连接步骤](../README.md#使用电脑)准备 ADB。在工具包根目录运行。**先执行第 1 步，按输出决定是否继续。**

| 步骤 | Windows PowerShell | macOS / Linux |
| --- | --- | --- |
| 1 · 只读 | `.\Run-M8T.cmd cache-check` | `adb -d shell -T sh -s -- check < adb/cache.sh` |
| 2 · 仅在下述条件满足时恢复 | `.\Run-M8T.cmd cache-restore` | `adb -d shell -T sh -s -- restore < adb/cache.sh` |
| 3 · 再次核对 | `.\Run-M8T.cmd cache-check` | `adb -d shell -T sh -s -- check < adb/cache.sh` |

- **Stock 600000 ms，无标记和锁**　已经是原厂十分钟等待，停在这里。
- **Current 120000 ms + Restore marker present，无锁**　仅在确认由自己用本工具改动、原来没有覆盖且之后没有其他改动时执行第 2、3 步。预期回到上一行。仅凭数字或标记不能证明来源。
- **上次恢复中断，已为 600000 ms 但仍有原标记**　若能确认是同一次恢复且没有锁，再次执行第 2、3 步。此时仅清理通过校验的空标记目录。
- **其他情况请停止**　例如机型或版本不符、锁仍在、标记缺失或异常、数值冲突、来源不明。不要新建标记、强制解锁、清空配置或重试旧版优化。仅凭状态输出无法排除并发修改。调试结束后可关闭 USB 调试。

脚本只撤销旧工具在 `activity_manager_native_boot` 添加的 `freeze_debounce_timeout`。原状态是该键缺失、冻结功能已启用、系统运行值为 600000 ms。恢复不会给所有应用解冻，已安排的计时可能仍然生效。这里的缓存指内存中的进程，与曲库、下载和音频缓存文件无关。

## 可选检查 · 是否有相同的终止记录

Windows 使用 `.\Run-M8T.cmd cache-exits`。macOS / Linux 使用 `adb -d shell -T sh -s -- exits < adb/cache.sh`。仅显式调用才检查。无需打开应用，脚本只在播放器上读取八款应用的退出历史，电脑收到固定简称和计数。

```text
qqmusic records 16 freezer 2 binder_main 0 binder_other 2
```

`records` 只计进程名与包名一致或以包名加冒号开头的留存条目。`freezer` 为其中退出原因 14 的条目。`binder_main` 和 `binder_other` 分别统计子原因 20 的主进程、其他进程。上例说明同一应用有两条子进程记录。仅靠计数无法确定是哪项服务、何时退出、当时是否播放或是否使用过旧策略。

系统留存有限，零只表示这批记录未发现。无匹配记录、读取出错或格式不符会显示 `unavailable`。输出可能反映应用使用偏好，分享前请自行检查。命令不读取歌曲、不清日志、不上传结果。排查持续占用可用[停播负载检查](../bench/IDLE.md)。

## 为什么撤回

单台 M8T V1.76，QQ 音乐标准版停播，USB 联机。下表分别以每次 `am_freeze` 和 `am_kill` 的事件时间计算。两次系统退出记录均为 `FREEZER`、子原因 `FREEZER BINDER TRANSACTION`。

| 后台播放进程 | 冻结至系统终止 | 终止至新进程启动记录 |
| --- | ---: | ---: |
| 旧等待生效时，期间做过只读检查 | 188.728 s | 1.197 s |
| 核对原厂值约 20 秒后仍出现冻结，测试助手时终止 | 335.416 s | 1.128 s |

第二个进程从启动到冻结约 126 秒，跨越了恢复操作，可能沿用了之前安排的计时。它不能充当完整的十分钟原厂对照。主进程和最近任务一直存在。第二次终止后 35–45 ms 内主进程记录 6 次 Binder 通信失败。进程启动时间不能代表音频中断时长或服务就绪时间。

[Android 13 参考实现](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android13-release/services/core/java/com/android/server/am/CachedAppOptimizer.java#1092)在解冻时检查冻结期间是否收到同步 Binder 调用，命中时可终止进程。因此记录终止的时间可能晚于实际调用。没有确认调用方，也不能排除调试活动的影响。这两次观察不足以单独归因于 120 秒，更不能解释所有前台卡顿。

早期 [Apple Music Classical 实验](../docs/measurements/cache.csv)曾在两分钟策略下观察到，冻结前主线程平均占单核 27.42%，冻结后的 32 秒内进程 CPU 计数不再增加。冻结后同一进程切回用时 261 ms，原设置下两次为 277 和 218 ms。可用 `python docs/measurements/system.py` 复算。单个应用短时减负不足以证明全机策略安全。

## English

**The two-minute option was retired in beta.2.** Older desktop bundles can still apply it. If you did not explicitly run `cache-early`, no recovery is needed. APK updates, uninstalling, disconnecting USB and animation recovery do not remove the override.

Use the original M8T on stock 1.76, Android 13, primary user and normal ADB shell. Finish playback and downloads. Connect just one player to a trusted computer. Use the beta.2 desktop ZIP and the commands in the table above, before any firmware update. Avoid concurrent tuning.

1. Run `cache-check`. Stock 600000 ms without a marker or lock means you are done.
2. Only if you know this toolkit set the override on this device and nothing else changed, require **Current 120000 ms**, **Restore marker present** and no lock. Run `cache-restore` once. It removes the override and checks the effective stock delay. After a known interrupted restore, stock plus the same valid marker and no lock permits a marker-only cleanup.
3. Run `cache-check` again. Confirm stock and no marker or lock. Stop on uncertainty, missing ownership evidence, locks or mismatches. Do not fabricate markers or reset the namespace. Existing timers may still fire.

Optional `cache-exits` (macOS/Linux: `adb -d shell -T sh -s -- exits < adb/cache.sh`) counts retained exit records locally on the player for eight music apps. Only exact package process names and colon suffixes count. Output lists matching records, freezer terminations and the Binder subset split by main and other processes. A zero only covers current history. No matching data, failures or unsupported formats produce `unavailable`. No raw logs, playback metadata or identifiers are returned. Review app labels before sharing.

The table above reports freeze-to-kill and kill-to-process-start intervals for two successive QQ Music playback processes. Playback was stopped. The second process was already running during rollback. It froze about 20 seconds after stock was confirmed. The original main process and task survived. [Android 13](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android13-release/services/core/java/com/android/server/am/CachedAppOptimizer.java#1092) can terminate a process at thaw after a synchronous Binder call while frozen. We cannot identify the caller, exclude diagnostic activity or establish that a shorter delay alone caused the events. No audio interruption or battery improvement was measured.
