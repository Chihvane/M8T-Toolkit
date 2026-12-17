# 每秒只做一次工作，为什么线程仍每秒获调度近百次？

[English](#english) · [30 秒后台自查](../THREADS.md) · [应用源码与 AAR](../../session-timers/README.md) · [定时数据](pulse.csv) · [应用库数据](session.csv) · [复算](verify_pulse.py)

一台山灵 M8T V1.76，Android 13。**真正执行的工作很少，线程仍可能反复检查下一个任务是否到期。** 在原厂系统上，只改变实验程序自己创建的线程池，就能把测试工作线程每秒获调度次数从约 97 次降到约 1 次。该策略需要开发者集成，还要管理线程退出。

> [!IMPORTANT]
> 下表测量独立程序的单条线程。已安装的 QQ 音乐、Apple Music 和其他播放器没有接入这个库。没有测出整机提速、实际播放改善或续航增幅。无需刷机，不能用 AAR 更新播放器。

## 两组证据的区别

**应用记录。** QQ 音乐标准版 21.0.7.3 的一段 15.566 秒记录中，主进程有 15 条非主线程每秒各获调度 90–106 次。约 4 分半之后，同一进程的历史退出记录中，有 13 条能按线程号和名称前缀对应到连续七个 Java 栈帧，涉及 `ThreadPoolExecutor.getTask`、`DelayedWorkQueue.poll` 和 `awaitNanos`。这 13 条在早先窗口合计占单核 18.20%，包括正常工作。另两条未匹配。此前另一窗口中有 12 条匹配，合计 16.96%。退出发生于界面测试期间，不能据此推断日常崩溃率或卡顿的直接原因。线程号重用、两次观察之间的行为变化、池配置和真实任务量仍有不确定性。

**与启动卡顿的关系。** 其中六条同类工作线程在这次主进程创建后约 7.3–7.5 秒才出现。此前记录中的首段主线程等待在点按图标约 6.8 秒后就已结束。至少这六条线程无法解释那一段停顿。还需分别定位启动阶段与熄屏阶段。

**独立复测。** 在另一个进程时段，两次约 30 秒的熄屏观测中，[公开自查方法](../THREADS.md)在两个相邻区间都按 90–110 次/秒筛选。两次各有 15 条，分别占单核 23.10% 和 23.01%。主线程另占 13.36% 和 13.29%，主进程总计 46.45% 和 46.64%。主进程已经包含这些线程，不含独立服务。没有将早期栈帧套用到后来的线程上。仅凭调度频率不能证明具体 API。

原始退出跟踪、设备标识、线程名与个人内容均不发布。下面两个实验使用相同设备上的自建线程池，探针无需读取其他应用。CSV 仅覆盖这两个实验。

## 方案一 · 应用开发者使用原厂接口

[Session Timers](../../session-timers/README.md) 每个有限生命周期的功能复用一条核心线程。调用方负责关闭。对照池开启 10 ms 核心超时，其他策略相同。每轮同时运行两组，交替启动顺序。任务周期依次为 900、1100、1100、900 ms。计时任务记录到达时间与线程一致性。

| 每个工作线程 | 调度次数/秒 | 单核占用 | 回调迟到上界中位数 | P95 | 最大值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原厂接口，允许核心超时 | 96.98 | 1.884% | 0.331 ms | 0.584 ms | 0.680 ms |
| 原厂接口，Session Timers | 1.04 | 0.027% | 0.367 ms | 0.781 ms | 0.909 ms |

每组 24 次计入统计的回调。900 ms 和 1100 ms 两组分别从 97.09 和 96.90 次/秒降至 1.11 和 0.98 次/秒。取消后再调用 `shutdown()` 到确认退出，四次中位数分别为 1.005 和 0.840 ms。单独的[生命周期测试](../../session-timers/SessionTimersTest.java)还覆盖任务运行中关闭、取消和重新创建。线程空闲时仍保留资源，未关闭的会话可能造成泄漏。回调迟到上界的中位数与 P95 均有增加，本实验不能验证音频实时性。

## 方案二 · Android 13 平台工程对照

[上一轮](QUEUE.md)只有一小时后才到期的任务。这里改为每秒执行一个固定频率任务。三个短超时配置合并报告，分别是允许默认核心超时、零核心、显式 10 ms 核心超时。每组各 36 次计入统计的回调。

| 短超时配置 | 调度次数/秒 | 单核占用 | 回调迟到上界中位数 | P95 |
| --- | ---: | ---: | ---: | ---: |
| 原厂平台 | 97.34 | 1.738% | 0.324 ms | 0.647 ms |
| 隔离的 Android 13 参考实现 | 96.35 | 2.406% | 0.377 ms | 0.632 ms |
| 隔离的候选实现 | 2.00 | 0.068% | 0.492 ms | 0.649 ms |

候选在最后一条符合条件的线程第一次超时后，改为等到下个任务、队首变化或队列清空。每次实际执行后仍可能有一次超时。比较算法时看后两行，它们采用相同的类迁移和构建方式，原厂系统类具有不同的加载和编译条件。另有两个控制组。原厂保留一条常驻核心时约 1.00 次/秒，将保活设为 5 秒时约 1.08 次/秒。后者可能延长空队列时的线程驻留。

## 测量与复算

- 两项实验共 304 次回调。每池 8 次，前两次预热，后六次在读取自身线程 `schedstat` 的两个采样点之间，合计 228 次。平台实验六轮，按原厂、参考、候选、候选、参考、原厂顺序进行，轮换五种配置的创建顺序。应用实验另有四轮。
- 调度率和单核占用按各组累计计数除以该组累计线程观测时长。调度次数与物理唤醒次数不同。每组仅有少量重复，未控制处理器实时频率，不能把各线程百分比乘以 QQ 的线程数。
- 调用 `getDelay` 前后取时，交叉缩小首个任务截止时间的范围。后续截止时间按固定周期推算。迟到上界等于回调开始时刻减去最早可能的截止时间。全部区间宽度最多 2.187 微秒，所有记录都不早于最迟可能的截止时间。P95 取升序第 ⌈0.95 × n⌉ 项。
- 在本目录用 Python 3.10+ 复算。第二条命令可选，使用 JDK 21、SDK 33 和 Build Tools 34.0.0，仅构建[原厂对照](Pulse.java)。[应用探针](../../session-timers/SessionProbe.java)在相邻的开发库目录构建。两条命令均不连接设备。

```sh
python -B verify_pulse.py
python -B build.py --pulse --sdk "/path/to/android-sdk"
```

原厂对照 JAR 的 SHA-256 为 `f7ac2979f3e63f9a85d751151579bf34a313c4a3151cfa04a9386a8a01d74135`。提供原创源码、匿名测量值和复算脚本。平台工程差异、厂商文件和改动后的系统类不在项目中，隔离候选的数据可复算，无法只靠这份仓库重建该候选。应用库可独立构建。

## English

On one M8T V1.76, 13 of 15 busy background workers from one historical QQ Music sample matched a later timed queue wait by process, thread ID and name prefix. Those 13 accounted for 18.20% of one core in the earlier interval. The observations were minutes apart. ID reuse and other work cannot be excluded. Six of the matched workers were created after the first recorded startup stall. The samples do not establish the cause of a hang or the amount of recoverable CPU time.

The [application library](../../session-timers/README.md#english) uses stock Android APIs. Four paired runs at 900 and 1100 ms reduced scheduled runs per test worker from 96.98 to 1.04 per second. CPU fell from 1.884% to 0.027% of one core. The median upper bound on callback lateness rose from 0.331 to 0.367 ms and P95 from 0.584 to 0.781 ms. Each session must be shut down by its owner.

A separate process-local platform experiment ran one real callback per second. The isolated reference and candidate recorded 96.35 and 2.00 dispatches per second. Their median lateness bounds were 0.377 and 0.492 ms. The public build produces the stock control. Isolated runtime changes are excluded. Across both experiments 304 callbacks completed, including 76 warmup calls. Use the commands above for offline verification and the optional stock build. No system files or installed music apps were changed. No claim is made about app speed, audio continuity or battery life.

[Android historical exit records](https://developer.android.com/reference/android/app/ApplicationExitInfo#getTraceInputStream()) · [Android 13 worker loop](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ThreadPoolExecutor.java#1062) · [Timed queue poll](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ScheduledThreadPoolExecutor.java#1224)
