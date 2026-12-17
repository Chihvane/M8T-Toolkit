# M8T 系统检查与动画调整 · System checks and animation controls

下文专指 `m8t.sh`。另有[旧版缓存策略检查与恢复](CACHE.md)及[单应用画像编译](ART.md)。This page covers `m8t.sh`. See [legacy cache policy recovery](CACHE.md#english) and [single-app ART](ART.md#english) for separate scripts. The early freeze option has been retired.

这份脚本适用于 **Shanling M8T、固件 1.76、Android 13（SDK 33）**。它要求当前用户为 0，USB 调试使用普通 ADB shell（UID 2000）。不需要 Root。只连接一台已授权的播放器，使用可信电脑与 Android SDK Platform-Tools。

在 Windows 上可从工具包根目录运行 `Run-M8T.cmd`。也可以在本目录的命令提示符、macOS 或 Linux 终端中执行下方命令。PowerShell 用户可直接运行上级目录的 `..\Run-M8T.cmd check`。

```sh
adb -d shell -T sh -s -- check < m8t.sh
```

| 操作 | 用途 |
| --- | --- |
| `firmware` | 只读核对两个性能配置文件的 SHA-256 和 8 条内核路径。不可见也可能是权限限制。|
| `check`（默认） | 只读检查系统策略、CPU、内存、温控、应用编译、桌面组件、动画和备份状态。 |
| `status` | 只读查看当前动画与已备份的原值，顺序为窗口、过渡、Animator。 |
| `apply` | 先备份再关闭三项全局动画，逐一回读。若已全部关闭，保留现状。 |
| `restore` | 恢复本机原值并回读，全部相符后移除备份。 |

按需将命令中的 `check` 换为表中操作。也可先推送脚本，再在播放器上运行同一份文件。

```sh
adb -d push m8t.sh /data/local/tmp/m8t.sh
adb -d shell sh /data/local/tmp/m8t.sh check
```

**适用范围**　关闭全局动画影响所有应用。它可能缩短切换画面等待，无法解决所有冷启动或播放卡顿。脚本不删除桌面组件，不改变 QQ 布局、应用编译、账号、播放或网络设置。组件数按用户 0 的 Launcher3 绑定和 Apple Music 提供方名称判断，4×3 与 4×1 为常见大小，未测实际网格。问号表示没有可靠信息。

### 如何读系统检查

- `always_finish_activities=1` 表示开启开发者选项「不保留活动」。如需频繁来回切换，可自行检查该开关。 `cached_apps_freezer` 是缓存应用冻结配置，无法证明具体进程被冻结。`unset` 表示未设键，`?` 表示无法可靠读取。省电的 `full` 和 `adaptive` 来自系统电源服务。
- `top-app` 与 `foreground` 显示 CPU 分组配置，不能推断某个线程实际跑在哪颗核心。policy0 和 policy4 分别给出调速器与最低、当前、最高策略频率，单位 kHz。无法读取的上限不会用标称峰值代填。
- 可用内存、空闲与总交换空间以 MiB 计。PSI some avg10 显示近 10 秒 CPU、内存和 IO 至少部分任务受阻的平均压力百分比。单次读数和已用交换空间都不能独立解释卡顿。可比较相近温控下的静置与操作阶段。
- 固定检查用户 0 的 14 个候选包，含两版 QQ 音乐、Apple Music 和古典版、Spotify、TIDAL、酷狗蝰蛇、山灵音乐、Chrome、Google WebView、系统界面、桌面、设置和 DocumentsUI。无法确认已安装的包不列出。版本只显示可识别的数字段。ART 按 arm64 / arm、状态和原因归组，`xN` 为匹配记录数，最多显示六组并提示其余组数。不同代码路径可有不同状态，不能据此推算编译覆盖率。
- 这些读数来自同一次检查的不同时刻。工具不输出安装路径与完整应用清单，分享前请留意应用和版本信息。

**恢复与隐私**　请先记下 `status` 中三项原值，尤其是计划升级固件时。设备上的 `/data/local/tmp/m8t-animations-v1/original` 保存原值及校验码，临时目录可能被清理。原值为 `null` 表示原键不存在，恢复时删除对应键。校验在本机使用用户 0 的 Android ID，不显示或保存 ID 原文。校验可发现误用或意外损坏，不能防范恶意 ADB 操作者。请勿把备份发给别人。

操作期间不要手动改动画或拔线。应用失败时脚本会尝试回退。若被强制中断，请先运行 `status`。有备份且当前各项为零或与原值一致时可重试 `restore`。出现其他非零值会停止，避免覆盖手工选择。如果提示 `Locked`，先确认没有其他操作在执行。只有确认是遗留空锁时，才运行 `adb -d shell rmdir /data/local/tmp/m8t-animations-v1/lock`，然后重试。不要递归清理该目录。备份遗失、系统变更或无法核验时，请参照事先记录在开发者选项中恢复可选档位。未保存原值时无法推断原配置。

---

## English

Use a trusted computer with Android SDK Platform-Tools and one authorized USB player. The script checks for **Shanling M8T, firmware 1.76, Android 13 / SDK 33**, active user 0 and ordinary ADB shell UID 2000. No root is required. From the package root on Windows, run `Run-M8T.cmd check`. For cmd.exe or a POSIX shell use the commands above in this directory.

- `check` is the read-only default. It reports system policies, CPU sets, frequency policies, memory and pressure readings, thermal status, app compilation, widget bindings, animations and backup state. Widget sizes are typical for the Apple Music providers on Launcher3. The tool does not measure the actual grid.
- `firmware` compares two configuration hashes and checks eight paths. Access restrictions can also hide a path.
- `status` shows current and saved window, transition and animator scales. Record all three before making changes.
- `apply` saves the values before disabling all three system-wide animations and checks each write. Repeated runs keep the first backup. When already disabled, this command leaves the device unchanged. Shorter transitions do not guarantee faster cold starts or uninterrupted playback. The script leaves compilation, app settings, accounts, playback, networking and widgets alone.
- `restore` reinstates the exact saved values, removes originally absent keys marked `null`, then removes the backup after verification. Restore before upgrading firmware. Do not unplug the player or change animation settings while running the tool.

The backup lives at `/data/local/tmp/m8t-animations-v1/original`. The system may clean temporary storage. Its checksum uses the local Android ID for user 0 without printing or storing the raw ID. This detects accidental corruption and device mismatches. A malicious shell user could forge it. Keep the backup private.

Failed application attempts trigger best-effort rollback. After an interruption, inspect `status` and retry `restore` if each scale is zero or matches the original. Other manual changes block recovery. If a lock remains after the process has stopped, remove only an empty stale lock with `adb -d shell rmdir /data/local/tmp/m8t-animations-v1/lock`. Keep the backup directory. If the backup is unavailable or cannot be verified, use your own notes to restore available scales in Developer options. Lost values cannot be inferred.

### Interpreting a system check

- `always_finish_activities=1` means “Don't keep activities” is selected. Check this developer option if you frequently switch apps. The cached-app freezer setting does not establish the state of any particular process. `unset` means a missing key and `?` means unknown. Battery saver full and adaptive states come from the power service.
- CPU sets show group configuration. Policy 0 and 4 show governor and minimum, current and maximum policy readings in kHz. These samples cannot establish actual thread placement or sustained clock rates.
- Memory and swap are in MiB. PSI some avg10 reports average partial stall pressure over a 10-second horizon as percentages. Compare idle and busy observations under similar thermal conditions. Swap usage alone does not identify a bottleneck.
- The report checks 14 fixed package IDs for user 0 across music, browser and system apps, omitting packages whose presence cannot be verified. Versions are limited to recognized numeric portions. ART rows are grouped by arm64 or arm, status and reason. `xN` counts observed rows, with up to six groups shown plus an overflow count. Split code paths can differ. Row counts do not measure compilation coverage.
- The readings are sampled sequentially. Installation paths and the full app inventory stay off the report. Review the listed apps and versions before sharing.

### 组件计数 · Widget counts

脚本只在识别到完整的 Widgets 至 Hosts 区段时给出组件数量。区段截断或重复时显示问号。

Widget counts require one complete Widgets section followed by Hosts. A truncated or repeated section yields a question mark.

## 离线测试 · Offline tests

```sh
python -B -X utf8 test_m8t.py
```

测试用模拟的 Android 命令与临时文件，未连接实机。需要 Python 3.9+，Windows 使用 Git for Windows 的 Bash，其他平台使用带有 `sha256sum`、`stat -c`、`awk` 和 `grep` 的兼容 shell。

Offline tests use mock Android commands and temporary files. They require Python 3.9+ with Git for Windows Bash or a POSIX shell with `sha256sum`, `stat -c`, `awk` and `grep`. They do not exercise Android's actual shell, permissions or settings provider.
