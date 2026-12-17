<div align="center">
  <img src="docs/mark.svg" width="68" height="68" alt="">
  <h1>M8T Toolkit · 山灵 M8T 流畅助手</h1>
  <p>原厂固件升级向导 · 离线验包 · 可回滚调校 · 帧耗时复测</p>
  <p><strong>助手 1.2.0-beta.2 预览版</strong>　/　Android 13　/　参考固件 V1.76　/　MIT</p>
  <p><a href="https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.2"><strong>下载 1.2 预览版</strong></a>　·　<a href="https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.1.0">稳定版 1.1.0</a>　·　<a href="docs/UPDATE.md">升级指南</a>　·　<a href="docs/EVIDENCE.md">实测方法</a>　·　<a href="CHANGELOG.md">更新日志</a>　·　<a href="docs/README.en.md">English</a></p>
</div>

> [!WARNING]
> **用过旧版 `cache-early` 的用户请先[恢复原厂等待](adb/CACHE.md)。** 停播期间，Android 先后两次终止已冻结的 QQ 音乐播放进程。beta.2 撤回了提前冻结选项。只安装或卸载 APK 不会撤销旧设置。没有运行过这条电脑命令的用户无需操作。

**预览版诊断**　[查滑动不跟手](bench/SCROLL.md) · [滑动时的大小核分配](bench/PACING.md) · [查应用打开慢](bench/LAUNCH.md) · [查停播后发热](adb/CHECK.md) · [查哪个进程仍在忙](bench/IDLE.md) · [30 秒筛查八款播放器](bench/THREADS.md) · [下载预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)

**停播后仍发热**　下载并解压上方预览分支源码，按[准备步骤](bench/THREADS.md)连接一台已授权、停播熄屏的 M8T。在源码根目录运行 `python -B -X utf8 bench/multi.py`，只检查八款播放器中正在运行的主进程。此项仅在预览分支提供。

用电脑查看应用最近的首次显示耗时，或采样约 12 秒查看后台负载。如果某款播放器停播后仍持续占用 CPU，可按进程查看它有没有真正冻结。这三项检查都无需重开应用。滑动检查需要手动打开目标列表。这些脚本收录在 beta.2 电脑工具包和预览分支源码中。

[**应用开发库 · Session Timers 0.1.0**](session-timers/README.md)　[周期任务实测](bench/timers/PULSE.md)中，单条测试线程的单核占用从 1.884% 降至 0.027%，回调迟到上界的 P95 从 0.584 增至 0.781 ms。AAR 需要开发者集成，不能直接安装或刷入。已安装的音乐应用未改动。

[**开发者实测 · 远期定时任务**](bench/timers/QUEUE.md)　三种短超时配置中，原厂线程池每秒各获调度约 97 次。独立候选在两个 6 秒等待窗口内各为 0 次，立即任务中位延迟比隔离参考组增加约 0.09 ms。没有修改播放器系统或测得音乐应用的提速幅度。

[**已有任务切回与固件调频实测**](bench/switch/README.md)　两款应用之间可双击最近任务键。预览分支另有 USB 调回脚本，遇到无效任务会停止。设置和助手各测三种方式，完整脚本含检查约需 1.41 秒。未验证音乐应用的提速幅度。

[**M8T 快切 0.2.0 · 独立 APK**](quick/README.md)　下拉通知栏，点一个按钮即可进入常用应用。支持 2 或 3 个入口，也可继续用应用列表或单应用直达。在一台 V1.76 上，正式测试的 11 次点按都进入了预期的设置或助手页面。未测音乐应用的实际提速。首次请先用设置试用，音乐应用可能自动续播。

[**M8T Frame Lab 0.2.0 · 可选的独立 APK**](bench/cores/README.md)　用模拟列表对比四种 CPU 调度方式。主线程限用大核时，固定计算中位耗时从 9.72 降到 5.57 ms，四轮超时帧从 1/192 变为 0/192，另一次复测却从 1/48 增至 2/48。单机实验仅影响测试程序，日常调校请看下方指南。

> [!NOTE]
> [系统与多应用指南 · 1.2 预览版](docs/SYSTEM.md)　查看系统负载、五款应用的启动记录、[缓存进程策略与恢复](adb/CACHE.md)和[单应用编译](adb/ART.md)。首页图表来自先前的桌面和动画调整，本次新增功能尚无整机提速结论。

**先看 M8T 的固件版本。** 已经是 V1.76 的用户可以直接做下方调校。旧版本用户请先在山灵「技术支持」中查看可用更新。助手支持中英文界面，可离线使用，无需 Root。

> [!IMPORTANT]
> **只有山灵原厂固件 ZIP 可供本地升级。** GitHub 的 APK 用于安装助手，工具包 ZIP 需要在电脑解压。请勿把工具包或 Source code 压缩包交给播放器的升级程序。

## 下载

### 1.2.0-beta.2 预览版

[播放器 APK](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.2.0-beta.2/M8T-Toolkit-1.2.0-beta.2.apk) · [电脑工具包 ZIP](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.2.0-beta.2/M8T-Toolkit-1.2.0-beta.2.zip) · [SHA-256](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.2.0-beta.2/SHA256SUMS-v1.2.0-beta.2.txt)

APK 只提供离线查看和引导，系统策略需要电脑。应用内笔记请先另记，回装低版本可能需要卸载。单次画像编译无法保证逐字节恢复。已在 M8T V1.76 上从 beta.1 覆盖升级到 beta.2，核对安装包、笔记保留与中英文指引，并卸载测试助手。

### 稳定版 1.1.0 与原厂固件

| 想做什么 | 选择文件或入口 | 在哪里使用 |
| --- | --- | --- |
| 升级播放器系统 | [山灵中国站](https://shanling.com/download/145) · [山灵国际站](https://en.shanling.com/download/123) | M8T「技术支持」内在线升级，或选原厂 ZIP |
| 检查固件、核对下载、查看调校步骤 | [M8T-Toolkit-1.1.0.apk](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/M8T-Toolkit-1.1.0.apk) | 在 M8T 文件管理器里打开。已有 1.0.0 可直接更新 |
| 在电脑验包、调整动画或测帧 | [M8T-Toolkit-1.1.0.zip](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/M8T-Toolkit-1.1.0.zip) | 解压后使用，含同一 APK、源码和测试 |
| 比对社区下载 | [SHA256SUMS.txt](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/SHA256SUMS.txt) | 对照 [APK 签名与校验方法](docs/UPDATE.md#校验社区文件) |

## 按症状调校

| 遇到的问题 | 先做一件事 | 怎样恢复 |
| --- | --- | --- |
| 停播后切换到其他应用，熄屏仍有耗电 | 用[停播负载检查](bench/IDLE.md)区分主进程和播放服务。保留原厂冻结等待 | 检查只读。曾主动启用两分钟等待的用户请看[恢复步骤](adb/CACHE.md) |
| 从设置或音乐应用回桌面时顿一下 | 如果桌面有 Apple Music「最近播放」大列表，长按外缘拖到「移除」。保留 4×1 播放控件，避免点到「卸载」 | 长按桌面空白处，从小组件重新添加。原空页和位置可能变化 |
| QQ 音乐打开后几秒特别卡 | 保留标准版和当前布局。短时离开从 QQ 首页按 Home，避免划掉 QQ 卡片或清理全部造成重新冷启动 | 无设置变化。长时间保留服务可能增加耗电 |
| 切换应用时动画拖得很长 | 在助手「概览」记下三项原值，按「调校」指引关闭窗口、过渡和动画程序时长缩放 | 手动改回记录值。使用脚本调整的用户用 `restore` 恢复 |

### 单台 M8T 实测

**后台负载与回切可靠性。** 在一次 Apple Music Classical 实验中，已冻结的进程连续 32 秒没有增加 CPU 时间。QQ 音乐有两次冻结中的播放进程被终止。系统分别在 1.197 秒、1.128 秒后记录到新进程启动，原任务仍在。观察期间均未播放，不能据此推算音频中断或整机提速。[时间线和限制](adb/CACHE.md) · [五款应用启动记录](docs/SYSTEM.md)

以下为早期桌面与动画对照，分别测量不同操作。

![在同一固件下，桌面最慢帧耗时缩短 73.3%，热切回 QQ 动画时间缩短 26.6%，QQ 回桌面动画时间缩短 78.0%](docs/results.svg)

| 测量项目 | 调整前 | 调整后 | 减少 | 每组次数 |
| --- | ---: | ---: | ---: | ---: |
| 设置回桌面，最慢帧中位数 | 154.38 ms | 41.15 ms | **73.3%** | 3 |
| 热切回 QQ，末次动画结束均值 | 405.78 ms | 297.74 ms | **26.6%** | 5 |
| QQ 回桌面，末次动画结束均值 | 511.71 ms | 112.67 ms | **78.0%** | 5 |

两组实验都在 **同一台 V1.76** 上完成。首项移除了 4×3 大组件，当时 QQ 在后台使用大字布局。后两项在默认布局下将三项动画从 0.5 倍改为关闭。样本有限，不能据此推算固件升级收益、整机提速或音质变化。QQ 冷启动数秒后仍可能因等待内存回收出现长停顿。

[逐轮匿名数据](docs/measurements/evidence.csv) · [测量口径和局限](docs/EVIDENCE.md) · [在自己的 M8T 上复测](bench/README.md)

## 快速开始

### 只用播放器

1. 核对下载后安装助手。若临时允许某个来源安装应用，可在安装后恢复原权限。
2. 进入「固件」查看本机版本、电量和空间。需要更新时按[原厂升级指南](docs/UPDATE.md)操作。手动下载的原厂包可以在这里选择并核验。
3. 已装 V1.76 可跳过刷写，进入「调校」。每次只改变一个项目，再到「复测」核对体感和数据。

### 使用电脑

**验固件包无需连接设备。** Windows 可右键 `Verify-M8T.ps1` 选择使用 PowerShell 运行。其他系统可用 `python firmware/verify.py "原厂文件.zip"`。[验包说明](firmware/README.md)

**诊断和调校需要 ADB。** 将 Google [Platform-Tools](https://developer.android.com/tools/releases/platform-tools) 解压为与 `Run-M8T.cmd` 同级的 `platform-tools` 文件夹，或加入 PATH。仅连接一台 M8T，在播放器上核对可信电脑的 USB 调试授权。Windows 双击入口默认只读。

| PowerShell 命令 | 操作 |
| --- | --- |
| `.\Run-M8T.cmd check` | 只读查询版本、ART 编译、Apple Music 组件、动画、内存与热状态 |
| `.\Run-M8T.cmd firmware` | 只读比对两份性能配置和八条系统路径，不能单凭路径判断加速效果 |
| `.\Run-M8T.cmd status` | 查看并另存当前三项动画值和备份状态 |
| `.\Run-M8T.cmd apply` | **可选写入**，先备份再关闭三项全局动画，已关闭则跳过 |
| `.\Run-M8T.cmd restore` | **恢复原值**，成功核对后删除脚本备份 |
| `.\Run-M8T.cmd art-check` | 1.2 预览版。只读检查八款播放器的编译状态 |
| `.\Run-M8T.cmd cache-check` | 1.2 预览版。只读查询全局缓存进程冻结等待与恢复标记 |
| `.\Run-M8T.cmd cache-exits` | 可选只读，在播放器上汇总八款应用的冻结终止次数。详见[判读方法](adb/CACHE.md) |
| `.\Run-M8T.cmd cache-early` | **已停用**。旧版压缩包仍可能含有该入口，请改用 beta.2 |
| `.\Run-M8T.cmd cache-restore` | **恢复缓存策略**，仅撤销对应的两分钟覆盖值，核对系统恢复十分钟等待 |

macOS / Linux 从项目根目录执行 `adb -d shell -T sh -s -- check < adb/m8t.sh`。前五项使用 `m8t.sh`。另见[缓存进程策略](adb/CACHE.md)和[单应用编译](adb/ART.md)。脚本只支持指定机型、1.76、Android 13、主用户和普通 ADB shell。用完可关闭 USB 调试。

> [!WARNING]
> 先另记三个原值。ADB 备份放在设备临时目录，可能被清理。升级系统前请在原固件恢复脚本所改的动画。使用过两分钟策略时先执行 `cache-check`，确认本工具的覆盖值与标记后执行 `cache-restore`。新固件可能不符合脚本机型检查。助手内笔记和 ADB 备份相互独立，卸载助手会删除笔记。若中断，先看[动画恢复](adb/README.md)和[缓存策略恢复](adb/CACHE.md)。

## 验证、隐私与参与

- 助手未声明 Android 权限。1.2 预览版按清单查询 14 款应用和系统组件的版本，显示温控、省电、可用内存、系统版本、动画、电量及空间。验包仅读取通过系统选择器指定的文件，不解压、不上传。官网链接交给外部浏览器。
- 已在参考机验证助手从 1.0.0 升到 1.1.0、选择约 1.27 GB 原厂 ZIP 并匹配摘要。系统固件未刷写。动画写入和恢复使用模拟测试。详见[验证记录](docs/EVIDENCE.md)。
- [构建与贡献指南](CONTRIBUTING.md) · [提交问题](https://github.com/Chihvane/M8T-Toolkit/issues/new/choose) · [MIT 许可](LICENSE)。独立社区项目，与山灵、腾讯和 Apple 无隶属关系。许可仅覆盖项目原创内容。

## English

An independent, offline M8T firmware guide and tuning toolkit. Use [Shanling](https://en.shanling.com/download/123) for stock firmware. Install the APK for guidance or extract the toolkit ZIP on a computer. Never flash any GitHub asset. [Full English guide, results and recovery](docs/README.en.md) · [Releases](https://github.com/Chihvane/M8T-Toolkit/releases)
