# 系统与多应用调校 · 1.2.0-beta.2

[中文首页](../README.md) · [English](#english) · [编译说明](../adb/ART.md) · [恢复动画](../adb/README.md) · [检测方法](../bench/README.md)

**从复现最慢的那个操作开始。** 例如打开资料库、回到桌面、再切回音乐应用。先确定是启动、页面切换还是音频中断，再决定是否改动。助手 APK 在播放器上使用，工具包 ZIP 在电脑解压。两者均不可交给系统升级程序。

<a id="home-and-tiles"></a>

## 回到桌面和下拉面板

在一台 V1.76 的安卓模式下，我们测试了两个系统入口。

| 测试 | 观察 | 实用建议 |
| --- | --- | --- |
| 临时桌面 | HOME 角色和启动解析均已指向测试桌面。按 Home 后，系统实际启动原厂 Launcher3。窗口管理服务在解析 HOME 前设置了首选活动 | 保留原厂桌面与播放小组件。仅检查默认应用页面无法验证切换结果 |
| 自定义快捷开关 | 系统弹出添加确认，确认后仍只有原来的八个开关。该机 SystemUI 的 `QSTileHost.loadTileSpecs` 从资源读取默认列表 | 不要反复改写磁贴列表。需要跨应用入口时，可试用[快切](../quick/README.md)的本地通知 |

以上是单机观察。没有测得重设首选活动本身的耗时。测试后已复核原桌面角色、解析结果、Apple Music 播放组件绑定和开关顺序。无需停用原厂桌面或切换纯音模式。

## 只用播放器

在「概览」或「调校」打开「系统与应用」。上方显示可用内存、温控和省电状态，下方列出山灵音乐、Apple Music、Apple Music Classical、TIDAL、Spotify、酷狗蝰蛇、QQ 音乐标准版及简洁版，还有 Chrome、WebView、系统设置、桌面、系统界面与文件选择器。读不到版本可能是包名不同或不可见。

| 现象 | 单独尝试一项 | 如何复核或撤回 |
| --- | --- | --- |
| 数个应用同时变慢 | 等待安装、同步或媒体扫描结束，温控恢复正常后重试 | 保持相同网络、播放状态和页面，无需改动系统 |
| 任何应用回到桌面都卡 | 检查是否有大列表小组件，先记下布局，试移除一个 | 用相同桌面页试三轮。可从小组件菜单加回，位置可能变化 |
| 切回时每次重新加载 | 检查开发者选项「不保留活动」。若误开，记下原值再关闭 | 不要从最近任务清除应用。对照同一页面后可恢复原值 |
| 一款应用打开数秒后停顿 | 先看历史帧，再做一次相同页面的短测 | 分开记录进程已在、进程不在两种情况，单看编译状态不能判断收益 |
| 音乐中断但画面正常 | 记下本地或串流、输出方式及时间 | 这里的帧统计无法测出音频掉帧或网络缓冲 |

助手无后台守护、系统写入或自动启动其他播放器的功能。升级安装预览版前，先另记应用内笔记。回装低版本可能需要卸载，卸载会丢失笔记。

## 在电脑上复测

使用 Android 13、V1.76、主用户和一台已授权 USB 调试的 M8T。安装可信的 [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。Python 脚本要求 3.10+，从工具包根目录运行，必要时追加 `--adb "adb 的完整路径"`。终端交互为中文。

| 范围 | 入口 | 能回答的问题 |
| --- | --- | --- |
| 14 项 | Windows 运行 `Run-M8T.cmd check` | 应用与系统组件的编译档位、CPU 分组、调频策略、可用内存、资源压力和温控如何 |
| 系统 | `Run-M8T.cmd firmware` | 两份性能配置是否与参考机一致，普通调试用户能否看到八条内核路径 |
| 17 项 | `python bench/system_report.py` | 上述 14 项及应用宝、APKPure、手机 QQ 是否有可用的历史绘制统计 |
| 13 项 | `python bench/app_window.py --help` | 可短测哪些应用。排除桌面、系统界面、文件选择器和 WebView |
| 8 款播放器 | [独立 ART 检查](../adb/ART.md) | 哪些仅为 `verify`，哪些已进行画像或全量编译 |

**先只读。** macOS、Linux 或 Windows 命令提示符可运行下列命令。PowerShell 用户可先进入 `cmd.exe`。

```sh
adb -d shell -T sh -s -- check < adb/m8t.sh
adb -d shell -T sh -s -- firmware < adb/m8t.sh
adb -d shell -T sh -s -- check < adb/art.sh
python -B -X utf8 bench/system_report.py
```

历史统计按应用分组，从新到旧逐段显示。不同时间窗、任务和版本不能直接排名。缺失、重叠或数据不完整时不估算。慢 UI 和卡顿帧会重叠。进程中的图形统计可能覆盖多页。

**手动短测。** 先确保耳机和音响安全，应用可能续播。每次运行只采一轮。停在桌面，按回车，等终端提示后立刻手动打开对应应用，保持亮屏和前台至结果显示。从提示起约 20 秒，在第 4 秒和结束时抽查焦点。帧统计的读取时间会略宽于系统计数窗口。若首屏过慢、弹窗或登录阻挡导致未通过检查，请单独记录失败轮次，避免只统计启动快的样本。

```sh
python -B -X utf8 bench/app_window.py com.android.settings
python -B -X utf8 bench/app_window.py com.shanling.MusicApp
python -B -X utf8 bench/app_window.py com.apple.android.music
```

每个状态重复至少三轮。记录版本、是否冷启动、所到页面、总帧数和 100 ms、1 s 及以上档的帧数。起点没有进程也可能漏掉中途重启。每轮只改一个条件，保留未改善的轮次。不要用耗时档数估计音频卡顿时长。

- `pressure_some_pct` 为窗口内至少一个任务因 CPU、内存或 I/O 资源等待的时间占比。它与 CPU 使用率含义不同。
- `vm_delta` 为系统换入、换出和主缺页事件增量。温控仅在两端采样。
- `observed_system_errors` 为期间观测到的性能服务申请或复位失败数。没有应用归属信息，空结果也可能是日志轮换。路径不可见、频率读数为问号或记录到错误均不足以证明限频。
- 工具仅在本机内存中解析图形统计和指定性能标签的日志，不清日志，不上传。分享前请检查报告是否透露应用使用偏好。

## 同一台 M8T 的五次启动

每个应用一轮，从桌面用系统启动器意图打开，观察约 20 秒，再回桌面。全程联网、无活动音频，温控起止均为 0，三项动画关闭。系统设置和四款播放器均在前台组，70 次抽样都允许使用 0–7 核。每轮至少一次读到小核簇 1,804,800 kHz 和大核簇 2,016,000 kHz 的策略频率。读数不代表持续频率或每个核心的实际执行频率。

| 应用 | 系统首条启动事件耗时 | 主线程累计排队 | ≥100 ms 档 / 新增帧 | 申请失败 / 复位失败 |
| --- | ---: | ---: | ---: | ---: |
| 系统设置 13 | 761 ms | 63 ms | 2 / 35 | 18 / 17 |
| 山灵音乐 3.9.90 | 665 ms | 141 ms | 4 / 142 | 23 / 22 |
| Apple Music 7.0.3 | 1,214 ms | 82 ms | 无可靠基线 | 18 / 17 |
| Apple Music Classical 3.0.2 | 1,646 ms | 107 ms | 6 / 33 | 23 / 22 |
| TIDAL 2.174.0 | 2,549 ms | 606 ms | 15 / 935 | 23 / 22 |

[匿名记录](measurements/launch.csv)中，`existing=1` 表示启动前已有主进程，仅 Apple Music 符合。山灵音乐还有第二条 560 ms 启动事件，未相加。启动事件取 `wm_activity_launch_time` 报告的耗时，无法代表内容全部就绪。排队来自主线程 `schedstat` 增量，包含启动后的观察时间。排队时间可分散在很多帧里。TIDAL 的页面在持续绘制，与静态页面的帧数不可直接对比。没有进行选曲或播放测试。

每轮的前 18 条性能服务申请失败顺序相同，第一条出现在发出启动命令后 69–119 ms，第 18 条在 107–157 ms。其后约 400–401 ms 出现四条 CPU 资源复位失败。五轮共 105 条申请失败，其中 72 条编号为 `[2,0]` 或 `[2,1]`。参考固件的这两项 CPU 频率接口对普通调试用户不可见。日志没有调用者，不能换算成卡顿占比、插件故障或修正接口后的收益。

短测结果里的 `launch_pattern_176` 只标记 50 ms 内相同的 18 条连续失败。其后的四条复位需在第 18 条之后 370–430 ms 内开始，且四条跨度不超过 10 ms。阈值基于以上五轮制定，尚未独立验证。未匹配时请保留原结果。

## 已测过的调整

下表来自同一台 V1.76 的早期实验。[逐轮数据](measurements/system.csv)只保留试验编号、模式和数值。解压后运行 `python docs/measurements/system.py` 可核对原始数据摘要并重算。工具 1.2 未参与这些试验。

| 实验 | 对照 | 变化 | 每档次数 |
| --- | --- | --- | ---: |
| 系统设置冷启动首屏 | verify → speed | 均值 581.33 → 549.33 ms，减少 5.5%。进程 PSS 增加 13.70 MiB | 6 |
| Apple Music 7.0.3 冷启动首屏 | speed-profile → speed | 均值 1,366 → 1,460 ms，PSS 增加 67.15 MiB。滑动卡顿帧占比 5.06% → 6.14% | 2 |
| 切回已驻留的 Apple Music | 原动画 → 三项 0.5 倍 | 动画结束均值 641.70 → 428.25 ms，缩短 33.3% | 2 |
| Apple Music 回桌面 | 同上 | 动画结束均值 840.10 → 528.36 ms，缩短 37.1% | 2 |
| Launcher3 进入驻留的 Apple Music 再返回 | 仅将桌面从 speed-profile 改为 speed | 桌面卡顿帧占比 24/237 → 27/224，未见改善 | 5 |

设置按 A/B/A/B 轮换，每轮三次，首屏后约 0.85 秒取样。Apple Music 编译试验每档两次，约第 18 秒取样，另一次恢复核对未计入。PSS 按比例分摊共享内存，帧占比按每档总帧数计算。仅保留了设置的 speed，Apple Music 和桌面均已恢复原档。全量编译不在本工具的写入范围内。

动画实验从桌面点击图标，按 Home 返回，原设置为窗口及过渡 1 倍、Animator 未写入。顺序为原设置、0.5 倍、0.5 倍、原设置。计时从系统启动标记到最后一次动画结束，不能代表页面可操作时间。桌面编译实验两档都在重启桌面、舍弃首次标记不全的返回并预热后测量。样本有限，不能推算其他应用、设备或固件更新的收益。

## 固件调度与应用卡顿

[切回与总线读数](../bench/switch/README.md)补测了 21 个窗口。旧 DDR 或 CPU 请求失败时，仍观察到最高策略档位，无法仅凭失败日志判定硬件锁在低频。另一次无采样器测试记录了双击最近任务键的实际显示时间。

[Frame Lab](../bench/cores/README.md) 是独立测试应用。四次设置冷启动都观察到活跃大核从 2 个增至 4 个。系统允许某个线程用 0–7 核，不表示八个核都在执行该线程。模拟列表的固定计算在大核上耗时更短，超时帧数却没有稳定改善。因此这里保留原调度策略。

- **播放器用户**　回切慢时先查[首次显示和进程记录](../bench/LAUNCH.md)。已有进程回到前台后还卡，优先用 `app_window.py` 对照同一页的长帧。停播后发热再查[进程负载](../bench/IDLE.md)。有前台播放服务的进程通常不符合缓存冻结条件。
- **固件维护者**　比较默认启动策略和短时前台加速时，建议同时记录主线程实际执行核心、可运行等待时间、首帧后的超时帧和后台吞吐。把真实播放中断和温升列为回退条件。请将系统设置、原生播放器和第三方播放器分开比较。

## 哪些操作会改变设备

[缓存策略脚本](../adb/CACHE.md)仅供检查及恢复旧版设置。一次停播检查中，系统曾因冻结期间的同步调用终止 QQ 音乐播放进程。请保留原厂等待。助手 APK 不执行任何 ADB 命令。

三个只读入口 `check`、`firmware`、`status` 不修改设置。原有 `apply` 仅关闭三项全局动画。按[恢复说明](../adb/README.md)先另记原值，再用同一台设备的备份执行 `restore`。这不会调整 CPU 或音频系统。

[单应用画像编译](../adb/ART.md)需要另行明确执行，且仅限通过检查的一个包。请先正常使用应用，等待空闲。不要批量编译。**原画像与编译文件无法精确回滚。** 需完整保留时只用检查功能。若从 `verify` 变成 `speed-profile`，仍需复测。

## English

On one V1.76 device in Android mode, the HOME role and resolver pointed to our temporary launcher, yet pressing Home opened stock Launcher3. A separate system confirmation for a custom tile left the original eight entries unchanged. This firmware reads a default tile list from resources. Neither observation measures rendering cost. [M8T Quick](../quick/README.md#english) offers an optional notification shortcut without changing Home or Quick Settings.

The separate [Frame Lab experiment](../bench/cores/README.md#english) observed two to four active big cores during four Settings launches. CPU eligibility alone cannot show where a thread ran. The synthetic workload finished calculations faster on big cores without a consistent reduction in missed deadlines. We kept the default scheduling policy.

For slow returns, check [launch history](../bench/LAUNCH.md#english) first. If the process survived, measure the same page with `app_window.py`. For heat after playback, [check individual processes](../bench/IDLE.md#english). Firmware maintainers evaluating a short foreground boost should capture actual CPU placement, runnable wait, missed deadlines after first display and worker throughput. Check audio continuity and heat separately for Settings, the stock player and third-party players.

[Earlier single-device trials](measurements/system.csv) can be checked with `python docs/measurements/system.py`. Settings cold starts averaged 581.33 → 549.33 ms with full compilation, at an extra 13.70 MiB PSS. Apple Music 7.0.3 took 1,366 → 1,460 ms and used 67.15 MiB more. The launcher's jank ratio also failed to improve. Apple Music and Launcher3 were restored. In a separate test, halving all animation durations shortened transitions into an already running Apple Music by 33.3% and back to Home by 37.1%. The latter contrast used just two trials per condition. These are animation timings, and none of these historical measurements quantify benefits of this preview or a firmware change.

This pre-release targets the M8T running Android 13, firmware 1.76, user 0. Install the APK for an offline status view or extract the ZIP on a computer. Never flash either file. Record any companion notes before updating. Downgrading may require uninstalling and losing notes.

Open **System and apps** for thermal status, battery saver, available memory and a bounded list of eight players and six system or browser components. If several apps slow down together, wait for scans or installs to finish. Check whether “Don't keep activities” is enabled if returning always reloads a page. Record any changes and restore the original settings after comparison.

Use the read-only commands above from the toolkit root in cmd.exe or a POSIX shell with one authorized USB device, trusted Platform-Tools and Python 3.10+. Pass `--adb` with the executable path if necessary. The computer tools use Chinese prompts. The graphics history covers 17 packages and separates time windows. Missing records are inconclusive. Avoid cross-app rankings.

For the 13 supported interactive targets, see `python bench/app_window.py --help`. Make audio output safe first. The app may resume playback. Start on Home, press Enter, wait for the prompt, then open the chosen app manually and keep it in front for 20 seconds. Repeat each condition at least three times, keeping the page, network, playback and process state comparable. Change only one variable. Compare new frame counts and the 100 ms and 1 s histogram ranges. Check for restarts, interruptions and dialogs. These measurements cannot establish audio dropouts.

The window starts at the prompt. Keep the app visible through the result. Focus is sampled at four seconds and near the end. Frame reads span a slightly wider interval than system counters. Record failed trials too, as slow starts can miss the first focus check.

Pressure stall time, paging and the filtered performance-service errors cover the entire system. They do not identify a caller. In one round each, Android Settings, Shanling Music, Apple Music, Classical and TIDAL showed the same first 18 resource request failures. See the [five samples](measurements/launch.csv). The 1.76 pattern matcher uses the order observed within 50 ms and separately looks for four resets about 400 ms later. This does not establish causality or the benefits of a firmware fix.

No raw logs are saved or uploaded by the scripts. Review output for private app preferences before sharing. See [animation recovery](../adb/README.md), [retired freeze option and recovery](../adb/CACHE.md#english) and [single-app ART](../adb/ART.md). Profile compilation is opt-in and cannot be reverted exactly. No firmware or CPU frequency changes are applied.
