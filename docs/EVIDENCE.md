# 实测与边界 · Measurements and limitations

[返回项目 / Project](../README.md) · [ADB](../adb/README.md) · [帧检测 / Frame checks](../bench/README.md)

## 复算公开数据 · Reproduce the figures

在项目根目录使用 Python 3.10+ 运行。脚本只读取同目录的[匿名 CSV](measurements/evidence.csv)，不连接设备。时间列使用相对纳秒，保留独立试次，剔除无效帧。各组分别计算，先用未舍入的数值计算差值和比例，最后取显示精度。

```sh
python -B docs/measurements/verify.py --lang both
```

| 操作 | 基线 → 调整后 | 耗时减少 |
| --- | ---: | ---: |
| 设置回桌面，含可见性变化帧 | 154.376 → 41.145 ms | 113.231 ms · 73.3% |
| 热切回 QQ 的末次动画 | 405.778 → 297.736 ms | 108.042 ms · 26.6% |
| QQ 回桌面的末次动画 | 511.708 → 112.670 ms | 399.038 ms · 78.0% |

Run the command above to validate the normalized CSV checksum, trial groupings and per-trial results. Relative time columns are in nanoseconds. Reductions use unrounded inputs. Both experiments were conducted on 1.76. No between-firmware comparison was made.

## 参考平台

以下均为单台山灵 M8T，Android 13（API 33），固件 1.76，标准版 QQ 音乐 21.0.7.3，Apple Music 7.0.3。保留原生分辨率。结果是开发时的观察，样本量小，复现时应分别记录版本、界面、网络、温度、播放状态和进程是否已存在。

| 操作 | 对照与指标 | 能得出的结论 |
| --- | --- | --- |
| 从系统设置按 Home | 移除 Apple Music「最近播放」大组件前，每次最慢帧 146.01、189.18、154.38 ms。移除后 47.28、41.15、32.75 ms | 该机的桌面卡顿减轻。小型播放控件保留。 |
| 三项动画由 0.5 倍调整为关闭 | 同一 QQ 进程，每档 5 次。从启动标记至末次动画标记的均值，进入 QQ 405.8 → 297.7 ms，回桌面 511.7 → 112.7 ms | 过渡等待缩短。没有测到手指触摸至首个可响应像素的时间。 |
| 保留或清理标准版任务 | 一次保留任务约 33 分钟后回切首帧约 112 ms。另一次移除任务后发生强停，重开前约 13 秒内系统统计有 8 帧达到 1 秒档 | 短时切换值得保留任务。这是两次自然使用观察，不能作配对加速比。 |
| 标准版冷启动 | 一次在启动约 6.1 秒时，主线程等待内存分配触发的垃圾回收约 656 ms | 调整系统动画后仍可能停顿。未定位对象分配来源，工具不会强制回收。 |

**桌面测量方法**　每次从桌面恢复事件起取 700 ms，计入可见性变化首帧和普通帧，以 FrameCompleted 减 IntendedVsync。每次取最大值，再取三次中位数。两组均有两次附加系统追踪，列表测量调用在移除后消失。顺序固定，设置首次打开和预热状态不同，QQ 当时采用大字布局。复测工具为减少对系统日志的依赖，以首个新增可见性变化帧为起点，数据应独立比较。不能将桌面变化推广到所有应用、音频性能或整机速度。

**固件检查**　与[山灵 1.76 下载页](https://en.shanling.com/download/123)获得的系统包对照，两份性能配置文件的 SHA-256 与设备一致。`firmware` 只读取摘要并查询路径是否可见。在参考机上，配置中的五条路径对普通 ADB shell 不可见，另有三条相关路径可见。一次普通启动期间观察到性能服务的 18 条请求失败。服务可能存在路径转换，权限也会影响可见性，不能由此确定所有加速失效或断言这些请求导致了应用内等待。不要把同名节点当作可直接互换的参数。

**格式选择**　项目没有修改系统镜像，未建立分区恢复验证流程。Android 应用签名与[系统升级签名和验证](https://source.android.com/docs/core/ota/sign_builds)分开处理。只分发独立 APK 和开源工具包。普通 APK 受 [Android 全局设置权限](https://developer.android.com/reference/android/provider/Settings.Global)限制，自动写入只在用户单独运行 ADB 动画操作时发生。脚本无法更改厂商底层调度实现。

## 1.1.0 验证记录

- 参考 M8T 先安装 1.0.0，再以相同证书覆盖安装 1.1.0。两个安装文件均与待发布包逐字节摘要一致，应用 UID 不变。新页面识别本机为 1.76，提示跳过刷写。
- 使用 Android 系统选择器选中临时复制的 1,269,452,465 字节原厂 ZIP，助手计算的 SHA-256 与[国际站参考值](UPDATE.md#国际站-v176-参考样本)相符。Windows PowerShell 和 Python 两种验包工具也匹配该文件。Java 另以同一包的内存数据流翻转一位，确认校验失败。
- 未打开系统更新器或写入任何系统镜像。仅删除本次已核实的临时原包与空目录并卸载测试助手，QQ 音乐标准版进程保留。副屏没有活动窗口时，帧工具只采用唯一的主屏焦点。新增测试覆盖副屏活动、焦点不明和只有副屏的情况。
- 测试集中在当前参考机。旧版本设备的实际固件安装、回退和启动救援未验证。升级资格以山灵给出的条件与设备提示为准。

Version 1.1.0 replaced 1.0.0 in place on the reference device. Android's document picker supplied the complete 1.76 sample. App, PowerShell and Python matched the same reference. Java rejected a one-bit change in memory. No system updater was launched. The temporary copy and test app were removed. Firmware installation, downgrade and rescue remain untested.

## 1.0.0 验证记录

- 使用 Android SDK 工具校验签名、四字节对齐、入口和权限声明。APK 仅声明两个应用的[包可见性查询](https://developer.android.com/training/package-visibility/declaring)，未声明任何权限。
- 在参考机安装签名 APK，核对安装文件摘要、三个中文页面、应用版本和三项动画读数，随后卸载。标准版 QQ 主进程保留。
- 在参考机的 Android shell 测试 `check`、`status` 和 `firmware`。帧解析器读取了实际 QQ 主进程与桌面的统计，还通过了一次助手回桌面的抽查。尚未用完整三轮交互流程或另一台 M8T 做独立复现。
- 通过模拟测试验证回滚、异常写入、错误机型、备份损坏、统计异常、Windows 入口与错误返回。此次实机验证没有执行 `apply` 或 `restore`，不保证断电、目录丢失或固件变化后能自动恢复。调整前另行记下原值。
- 这里仅公开匿名汇总。未附固件、第三方安装包、原始跟踪文件、设备备份或私人媒体。

## English

All observations come from one M8T on Android 13 and firmware 1.76. Versions were QQ Music standard 21.0.7.3 and Apple Music 7.0.3. No universal speedup is claimed.

- **Home** · Three returns from Settings before removing the large Recently Played widget had peak frame durations of 146.01, 189.18 and 154.38 ms. Three after removal measured 47.28, 41.15 and 32.75 ms. The small media controls stayed. Each trial took the worst completed frame within 700 ms of launcher resume, including visibility changes. The median went from 154.4 to 41.1 ms. Ordering, warm-up and tracing matter. QQ was in its large-text layout for this particular experiment. The public benchmark uses a visibility frame as its anchor, so compare only like-for-like trials.
- **Transitions** · Five warm trials per configuration in the same QQ process compared 0.5× with zero for all three scales. Average final animation markers changed from 405.8 to 297.7 ms on entry and 511.7 to 112.7 ms on return. These are animation markers. Input readiness and audio remain unmeasured.
- **Cold starts** · One retained task resumed with a first frame around 112 ms after 33 minutes. A separate launch following task dismissal and force-stop showed eight frames in bins of at least one second within roughly 13 seconds. A cold-start trace also showed a main thread waiting about 656 ms for allocation-related garbage collection. These are separate observations without a matched control.
- **Firmware** · Two configuration hashes matched those from a vendor package. Five configured paths were invisible to the shell and three alternative paths were visible. Eighteen failed performance requests were observed during one launch. Path translation, permissions and other causes remain possible. This does not establish the cause of the application pause. No kernel settings, thermal controls, profiles, partitions or firmware images are modified by this project.
- **Verification** · APK signature, alignment, launch activity and permissions were checked. The signed app was installed, its digest and three Chinese pages checked, and then uninstalled on the reference player. The QQ process stayed alive. Read-only checks ran on the Android shell. Both graphics parsers read live counters and one return from the helper to Home was checked. The full interactive benchmark and additional devices remain unverified. Windows command routing and animation write/recovery logic were tested with mocks. Keep independent notes before using the optional system-wide animation changes.
