# 实测与边界 · Measurements and limitations

[返回项目 / Project](../README.md) · [ADB](../adb/README.md) · [帧检测 / Frame checks](../bench/README.md)

## 参考平台

以下均为单台山灵 M8T，Android 13（API 33），固件 1.76，标准版 QQ 音乐 21.0.7.3，Apple Music 7.0.3。保留原生分辨率。结果是开发时的观察，样本量小，复现时应分别记录版本、界面、网络、温度、播放状态和进程是否已存在。

| 操作 | 对照与指标 | 能得出的结论 |
| --- | --- | --- |
| 从系统设置按 Home | 移除 Apple Music「最近播放」大组件前，每次最慢帧 146.0、189.2、154.4 ms。移除后 47.3、41.1、32.8 ms | 该机的桌面卡顿减轻。小型播放控件保留。 |
| 三项动画由 0.5 倍调整为关闭 | 同一 QQ 进程，每档 5 次。从启动标记至末次动画标记的均值，进入 QQ 405.8 → 297.7 ms，回桌面 511.7 → 112.7 ms | 过渡等待缩短。没有测到手指触摸至首个可响应像素的时间。 |
| 保留或清理标准版任务 | 一次保留任务约 33 分钟后回切首帧约 112 ms。另一次移除任务后发生强停，重开前约 13 秒内系统统计有 8 帧达到 1 秒档 | 短时切换值得保留任务。这是两次自然使用观察，不能作配对加速比。 |
| 标准版冷启动 | 一次在启动约 6.1 秒时，主线程等待内存分配触发的垃圾回收约 656 ms | 调整系统动画后仍可能停顿。未定位对象分配来源，工具不会强制回收。 |

**桌面测量方法**　每次从桌面恢复事件起取 700 ms，计入可见性变化首帧和普通帧，以 FrameCompleted 减 IntendedVsync。每次取最大值，再取三次中位数。两组均有两次附加系统追踪，列表测量调用在移除后消失。顺序固定，设置首次打开和预热状态不同，QQ 当时采用大字布局。复测工具为减少对系统日志的依赖，以首个新增可见性变化帧为起点，数据应独立比较。不能将桌面变化推广到所有应用、音频性能或整机速度。

**固件检查**　与[山灵 1.76 下载页](https://en.shanling.com/download/123)获得的系统包对照，两份性能配置文件的 SHA-256 与设备一致。`firmware` 只读取摘要并查询路径是否可见。在参考机上，配置中的五条路径对普通 ADB shell 不可见，另有三条相关路径可见。一次普通启动期间观察到性能服务的 18 条请求失败。服务可能存在路径转换，权限也会影响可见性，不能由此确定所有加速失效或断言这些请求导致了应用内等待。不要把同名节点当作可直接互换的参数。

**格式选择**　项目没有修改系统镜像，未建立分区恢复验证流程。Android 应用签名与[系统升级签名和验证](https://source.android.com/docs/core/ota/sign_builds)分开处理。只分发独立 APK 和开源工具包。普通 APK 受 [Android 全局设置权限](https://developer.android.com/reference/android/provider/Settings.Global)限制，自动写入只在用户单独运行 ADB 动画操作时发生。脚本无法更改厂商底层调度实现。

## 1.0.0 验证记录

- 使用 Android SDK 工具校验签名、四字节对齐、入口和权限声明。APK 仅声明两个应用的[包可见性查询](https://developer.android.com/training/package-visibility/declaring)，未声明任何权限。
- 在参考机安装签名 APK，核对安装文件摘要、三个中文页面、应用版本和三项动画读数，随后卸载。标准版 QQ 主进程保留。
- 在参考机的 Android shell 测试 `check`、`status` 和 `firmware`。帧解析器读取了实际 QQ 主进程与桌面的统计，还通过了一次助手回桌面的抽查。尚未用完整三轮交互流程或另一台 M8T 做独立复现。
- 通过模拟测试验证回滚、异常写入、错误机型、备份损坏、统计异常、Windows 入口与错误返回。此次实机验证没有执行 `apply` 或 `restore`，不保证断电、目录丢失或固件变化后能自动恢复。调整前另行记下原值。
- 这里仅公开匿名汇总。未附固件、第三方安装包、原始跟踪文件、设备备份或私人媒体。

## English

All observations come from one M8T on Android 13 and firmware 1.76. Versions were QQ Music standard 21.0.7.3 and Apple Music 7.0.3. No universal speedup is claimed.

- **Home** · Three returns from Settings before removing the large Recently Played widget had peak frame durations of 146.0, 189.2 and 154.4 ms. Three after removal measured 47.3, 41.1 and 32.8 ms. The small media controls stayed. Each trial took the worst completed frame within 700 ms of launcher resume, including visibility changes. The median went from 154.4 to 41.1 ms. Ordering, warm-up and tracing matter. QQ was in its large-text layout for this particular experiment. The public benchmark uses a visibility frame as its anchor, so compare only like-for-like trials.
- **Transitions** · Five warm trials per configuration in the same QQ process compared 0.5× with zero for all three scales. Average final animation markers changed from 405.8 to 297.7 ms on entry and 511.7 to 112.7 ms on return. These are animation markers. Input readiness and audio remain unmeasured.
- **Cold starts** · One retained task resumed with a first frame around 112 ms after 33 minutes. A separate launch following task dismissal and force-stop showed eight frames in bins of at least one second within roughly 13 seconds. A cold-start trace also showed a main thread waiting about 656 ms for allocation-related garbage collection. These are separate observations without a matched control.
- **Firmware** · Two configuration hashes matched those from a vendor package. Five configured paths were invisible to the shell and three alternative paths were visible. Eighteen failed performance requests were observed during one launch. Path translation, permissions and other causes remain possible. This does not establish the cause of the application pause. No kernel settings, thermal controls, profiles, partitions or firmware images are modified by this project.
- **Verification** · APK signature, alignment, launch activity and permissions were checked. The signed app was installed, its digest and three Chinese pages checked, and then uninstalled on the reference player. The QQ process stayed alive. Read-only checks ran on the Android shell. Both graphics parsers read live counters and one return from the helper to Home was checked. The full interactive benchmark and additional devices remain unverified. Windows command routing and animation write/recovery logic were tested with mocks. Keep independent notes before using the optional system-wide animation changes.
