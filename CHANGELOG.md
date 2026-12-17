# 更新日志 · Changelog

助手版本与播放器的固件版本分别编号。The toolkit and device firmware have independent version numbers.

## 预览分支 · Unreleased

- 新增[多应用熄屏检查](bench/THREADS.md)，交错采样八款播放器中正在运行的主进程。
- A [read-only check](bench/THREADS.md#english) now covers active main processes across eight supported players.

- 新增 [Session Timers 应用开发库](session-timers/README.md) 与 [304 次周期回调实验](bench/timers/PULSE.md)。提供 Android 13 AAR 构建与匿名数据，保留现有 APK 与发行版。
- Added a source-built [application library](session-timers/README.md#english), lifecycle tests and [periodic scheduling measurements](bench/timers/PULSE.md#english). Existing APKs and releases are unchanged.

- [定时线程池](bench/timers/QUEUE.md)新增原厂与两种独立实现的 720 个任务、429 个断言和离线复算。仅供开发者，未更新固件或 APK。
- Added a [scheduled queue experiment](bench/timers/QUEUE.md#english) with 720 timed jobs, 429 checks and an offline verifier. No change to shipped firmware or APKs.

- [滑动检查](bench/PACING.md)新增可选 `--cpu`。同时显示主线程运行与排队时间、两簇运行计数。附 16 次设置页滑动对照。只读命令不会启用固定性能模式。
- Added optional main-thread CPU cluster and wait counters to manual scroll checks. Includes 16 Settings gestures in a separate fixed-performance experiment.

- 新增[停播后线程检查](bench/THREADS.md)，可选八款播放器。另附[系统计时容差与线程池实测](bench/timers/SLACK.md)，解释减少空转和延迟任务的取舍。
- Added a read-only thread check for eight players and an independent Android scheduling experiment. Neither changes installed players or firmware.

- 新增[已有任务调回脚本和两组实测](bench/switch/README.md)。脚本经电脑 USB 连接在播放器上运行，仅调回设备现有任务。已发布的 APK 与桌面 ZIP 保持原样。
- Added a guarded USB task switch and separate measurements of presentation timing and DDR policy. Existing release assets are unchanged.

## [M8T Quick 0.2.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/quick-v0.2.0) · 独立预览版 / Standalone preview

- [多应用直达](quick/README.md)支持 2 或 3 个按钮。验证了覆盖升级、原有入口、目标失效处理和[11 次点按](quick/rows.csv)。多应用模式会显示应用名称。
- Added an opt-in notification with two or three app names. Checked upgrade from 0.1.0, legacy routes, stale target handling and 11 taps on V1.76.

## [M8T Quick 0.1.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/quick-v0.1.0) · 独立预览版 / Standalone preview

- [M8T 快切](quick/README.md)增加本地应用列表、常用入口和可选静音通知。系统设置与快切间切换，无需更换桌面。附[匿名数据](quick/measurements.csv)和[固件观察](docs/SYSTEM.md#home-and-tiles)。
- Separate Android 13 APK with favorites and an optional silent notification shortcut. Includes six observed app transitions and offline verification. The toolkit APK and firmware are unchanged.

## [1.2.0-beta.2](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.2) · 预发布 / Pre-release

- **撤回提前冻结。** 观察到两次停播状态下的播放进程终止。请按[原机恢复指南](adb/CACHE.md)核对标记。升级 APK 不会自动恢复系统设置。
- **Early freezing retired.** Android terminated a frozen playback process twice while playback was stopped. Follow the [recovery steps](adb/CACHE.md#english) on the original player. An APK update alone leaves the system setting unchanged.
- 新增可选只读命令 `cache-exits`，汇总八款播放器有限的历史退出记录。Optional, on-device counts of retained exit records for eight players. No raw history is returned.
- 助手概览新增双语恢复指引。The helper now explains recovery in Chinese and English.

### 本次电脑工具包包含的预览分支改动 · Preview tools included in the desktop ZIP

- [滑动时间检查](bench/SCROLL.md)把同一列表的应用帧与显示时间逐项对照。附系统设置的 12 次冷启动和 48 次滑动记录，以及离线复算。保留默认渲染设置。
- [Scroll timing](bench/SCROLL.md#english) matches one list's app frames to presentation timestamps. Includes 12 Settings starts, 48 gestures and offline verification. Default rendering retained.

- [M8T Frame Lab 0.2.0](bench/cores/README.md) 为独立实验 APK。附四种线程分配的帧统计、8 次设置启动对照、可选 DEX 采样器源码和离线复算。原助手及固件保持不变。
- [M8T Frame Lab 0.2.0](bench/cores/README.md#english) adds a separate opt-in benchmark, frame aggregates, eight Settings launches, DEX sampler source and offline checks. Existing toolkit packages and firmware are unchanged.

- 新增[停播后 CPU 检查](bench/IDLE.md)，分别显示主进程、其他进程的区间占用和冻结状态。附 QQ 音乐单机记录。历史参数仅用于解释当时的对照。
- [Player idle check](bench/IDLE.md#english) separates main and companion CPU usage from point-in-time freeze flags. Includes a single-device QQ Music case study. The settings in the measurements are historical.

- 新增[应用启动记录](bench/LAUNCH.md)，只读查看选定应用的首次显示耗时和主进程事件。已在 M8T V1.76 上测试预览版 APK 的安装、冷启动和卸载。
- [Launch history](bench/LAUNCH.md#english) reports first displays and matching process events for one selected app. Tested preview APK installation, cold starts and removal on M8T V1.76.

- [Android 13 定时线程池](bench/timers/README.md)提供独立实验源码与 504 个任务的汇总和计时。不会改变第三方应用。
- The [timer benchmark](bench/timers/README.md#english) includes standalone source and timings for 504 jobs. It changes no installed apps.
- 新增[固件与后台负载自查](adb/CHECK.md)，包括只读 Android 脚本、模拟测试与 12 次设置冷启动对照。已发布文件保持不变。
- Added a [read-only Android check](adb/CHECK.md#english), synthetic tests and results from 12 controlled Settings starts. Existing releases are unchanged.

## [1.2.0-beta.1](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.1) · 预发布 / Pre-release

- [系统与应用](docs/SYSTEM.md)显示温控、省电、可用内存和 14 项应用与组件版本。System status and a bounded list of app and component versions.
- 电脑端可读 CPU 策略、资源压力、历史帧统计及单应用观察窗口。Read CPU policy, pressure, graphics history and manual app samples on a computer.
- [单应用 ART](adb/ART.md)默认只读。仅显式请求时允许为符合条件的一款应用请求画像编译，无法精确回退。Single-app profile compilation is opt-in and has no exact rollback.
- 旧版曾提供两分钟冻结等待，[现已撤回](adb/CACHE.md)。The old two-minute freeze delay was withdrawn in beta.2.
- 未包含系统镜像、厂商文件或刷写功能。No firmware image, vendor files or flashing support.

## [1.1.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.1.0)

### 新增 · Added

- 助手「固件」页增加山灵官网入口、版本提示、电量和空间读数、离线 SHA-256 文件核验。Official links, version guidance, battery and storage readings, and a local firmware checker.
- Windows PowerShell 与跨平台 Python 验包工具。Offline desktop checkers for the international V1.76 sample.
- [匿名实测数据与计算程序](docs/EVIDENCE.md)、中英文指南及反馈模板。Anonymized trials, reproducible metrics, bilingual guides and issue forms.

### 修正 · Fixed

- 允许明确空闲的副屏，继续拒绝焦点冲突。The benchmark tolerates inactive secondary displays while rejecting ambiguous focus.
- 统一从未舍入的数值计算展示比例。修正末次桌面测量的舍入表示，精确读数为 32.749789 ms。Reported percentages use unrounded measurements.

### 兼容性 · Compatibility

1.0.0 可直接升级，证书不变。没有新增 Android 权限。原厂系统没有改动。The companion supports in-place updates with the existing signer and no new permissions. No firmware is bundled or flashed.

[完整变更 / Compare](https://github.com/Chihvane/M8T-Toolkit/compare/v1.0.0...v1.1.0)

## [1.0.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.0.0)

初版离线助手、可恢复动画脚本和桌面及 QQ 帧工具。Initial offline companion, reversible animation controls and frame diagnostics.
