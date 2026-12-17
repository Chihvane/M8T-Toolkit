# M8T 1.76 · 固件与后台负载自查

[English](#english) · [Android 脚本](m8t-check.sh) · [本地模拟测试](test_check.py)

适合排查停播后整机仍忙、切换多个应用都卡的情况。先在桌面停留片刻，再测同一操作。脚本只读，约 12 秒。它不播放音乐、不写设置、不申请 Root、不清日志。无需安装 APK，也没有要刷入的文件。

如需排查停播后的进程重启，可单独查看[历史退出计数](CACHE.md)。本脚本不读取退出历史，看到 120000 ms 时仅提示检查来源。

## 使用

1. 使用可信电脑上的 Android SDK Platform-Tools。只接一台山灵 M8T，解锁并允许本次 USB 调试。要求标准 ADB shell、主用户、Android 13、1.76、SoC ID 394、内核 5.15.137。其他设备会退出。
2. 下载 [m8t-check.sh](m8t-check.sh) 的原始文件，保留 LF 换行，先查看内容。进入文件所在目录，在 **Windows 命令提示符**、macOS 或 Linux 执行下方命令。PowerShell 可先输入 `cmd.exe` 进入命令提示符。

```sh
adb -d shell -T sh -s < m8t-check.sh
```

3. 看到 `sample complete` 后记录本次场景。建议分别在正常使用、暂停并回桌面 3 分钟后各做两次，保持网络、充电和亮屏条件一致。不需要强行停止应用。调试完成后可断开 USB，按原状关闭调试。

## 怎样判断

| 输出 | 含义和下一步 |
| --- | --- |
| `reference`、`different`、`unknown` | 本机文件与单台参考机的 SHA-256 相同、不同或不可读。仅比较性能服务及三份配置。不能作为签名或整包真伪验证 |
| `visible`、`unavailable` | 当前 shell 能否看到节点。缺失和权限不足都可能导致不可见。不要直接改写调频节点 |
| `freezer`、`timeout_ms` | 系统进程冻结功能及等待时间。等待时间仅针对符合条件的缓存进程。播放服务可能一直不会进入此状态 |
| `performance_events` | 读取已有的三个性能标签，末尾最多 600 行中匹配当前性能进程的错误与警告。各计数可能指向同一次请求，不能相加，不限于这次采样。无记录显示 unknown |
| `one_core_pct` | 在两端具有相同进程号及创建时刻的进程组，100 表示占用一个逻辑核。只列内置的常用播放器、两家商店及部分系统服务。缺行不代表零占用 |
| `unpaired_observations` | 未配对的进程快照条数，包括进程重启。非零时先重测 |
| `pressure_some_pct` | 采样时段内，至少有任务因 CPU、存储或内存资源而等待的时间占比。与每个应用的 CPU 占用分开看。过短或跨长时间休眠的采样会判为无效 |

如果某播放器在停播后仍多次持续耗用 CPU，先检查下载、同步和播放服务。前台播放服务无法靠缩短缓存等待解决。保留回切任务时，不要强制终止。切换到其他应用后仍慢，可把复现步骤、版本和汇总计数交给厂商。

**隐私**　进程表与日志在 Android 内部筛选。只输出已选应用的分类与统计，不输出原始日志、进程号、序列号或音乐内容。标签仍能反映运行中的应用。公开反馈前请自行去除不想分享的行。脚本不连接外网。

## 一台实机的对照

系统设置首页，每组 3 次冷启动，每次上下各滑两次。三种动画缩放均为 0，原生分辨率，保持联网。两次实验分别取默认对照。按每帧的完成时间和系统截止时间比较，统计所有有效滑动帧。没有将这些帧当作独立用户。

| 条件 | 首屏平均 ms | 滑动超过截止时间 | 主线程平均运行 ms / 手势 |
| --- | ---: | ---: | ---: |
| 第一轮默认 | 531.0 | 19 / 820 | 167.40 |
| 每帧 CPU 目标从 70% 改为 55% | 533.0 | 17 / 828 | 166.35 |
| 第二轮默认 | 525.3 | 23 / 882 | 166.47 |
| 关闭绘制耗时上报 | 530.7 | 19 / 850 | 166.39 |

共 12 轮完整对照、48 次手势。另有一次预试、一次初始截止时间缺失和两次帧计数不同步，均未用于对照。重新取样时允许等待计数同步，仍要求逐帧记录总数吻合。关闭上报后，上滑超时从 6/367 变为 8/346，下滑从 17/515 变为 11/504。样本有限，两项均恢复默认。此工具不修改这些开关。参见 [Android 13 HWUI 参数定义](https://raw.githubusercontent.com/aosp-mirror/platform_frameworks_base/android-13.0.0_r1/libs/hwui/Properties.h)。

包括预试和中断轮在内，16 次设置启动都出现了相同的错误序列，含 DDR 和低功耗节点读取失败、两种资源不支持。最初 15 行日志间隔为 2–6 ms。时序无法说明失去加速后慢了多少。只读工具只显示已有日志计数，不复现这组实验。

## English

Run the [raw script](m8t-check.sh) from its directory in **Windows Command Prompt**, macOS or Linux using a trusted computer, Android SDK Platform-Tools and one authorized USB device.

```sh
adb -d shell -T sh -s < m8t-check.sh
```

Requires a stock ADB shell, primary user, M8T 1.76, Android 13, SoC ID 394 and kernel 5.15.137. Keep the LF line endings. The script runs from stdin, without an install, configuration writes, playback or root. Unplug and restore your usual USB debugging setting after testing.

- Compare repeated samples under similar conditions, including three minutes after returning home with playback paused. Wait for `sample complete`. File checks compare just four SHA-256 digests with one reference unit. A node may be unavailable because of permissions. Neither finding validates firmware authenticity.
- The service counters use up to the last 600 lines filtered by three performance log tags, then select the current service PID and warnings/errors. They can include older events. A failed request may produce several lines. Missing records produce `unknown`. These counters cover a different interval from the CPU sample.
- CPU time is in percent of one logical core, summed across matching processes. Only a fixed selection of players, two stores and core services is shown. Unmatched observations include process restarts. Check downloads and active services before interpreting high idle usage. Cached process timeouts do not fix active foreground services. Pressure is the share of time with at least one task waiting for a given resource.
- Filtering happens on Android. No raw logs, identifiers or media leave the player through the script. Group labels can still reveal running applications. Review output before sharing. The script makes no external connections.
- In the table above, each row covers three cold launches of Settings and twelve swipes. Rows 1 and 3 are the respective defaults, row 2 uses a 55% frame CPU target and row 4 disables HWUI timing reports. Columns show mean launch time, missed deadlines and mean UI thread CPU time per gesture. Both changes were reverted. No clear improvement was established. A pilot and three incomplete runs were excluded. Across all 16 starts, a recurring vendor error sequence showed DDR and low-power node read failures. Its log timestamps cannot establish lost performance or explain seconds of lag.
- To run the synthetic tests without a device, use `python -B test_check.py` with Python 3.10+ and an ordinary POSIX shell with awk, or Git for Windows in its default location.
