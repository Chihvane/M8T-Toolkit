# 远期任务还在，线程为什么每秒运行近百次？

[定时线程池](README.md) · [English](#english) · [回归测试](Stress.java) · [延迟测量](QueueMeter.java) · [匿名数据](queue_samples.csv) · [离线复算](verify_queue.py)

在一台山灵 M8T V1.76 上，我们让五个独立的定时线程池各等待一个 **一小时后才到期** 的任务。原厂系统中，三个采用短超时的工作线程每秒各获调度约 97 次。改用只在测试进程内加载的候选实现，三者在两个约 6 秒的观测窗口里都没有新增调度。立即任务的中位延迟比未修改的参考实现增加约 0.09 ms。

> [!IMPORTANT]
> 这是 Android 平台开发实验。没有修改 M8T 上的系统库或任何音乐应用。没有测出 QQ 音乐、Apple Music 等真实应用的 CPU 降幅，也未测续航、界面流畅度或音频连续性。普通使用者无需运行测试或调整调度参数。

[后续实验 · 周期任务与开发库 / Periodic tasks and the Android library](PULSE.md)

## 先分开看两种状态

一个工作线程等满保活时间后，如果队列为空，它可以退出。还有远期任务而且只剩一个工作线程时，它仍要负责未来的工作。Android 13 的[取任务逻辑](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ThreadPoolExecutor.java#1035)和[延迟队列限时等待](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ScheduledThreadPoolExecutor.java#1203)在特定配置下会反复碰到 10 ms 超时。应用开发者可先按 [Android API 说明](https://developer.android.com/reference/java/util/concurrent/ScheduledThreadPoolExecutor)检查零核心和允许核心超时的用法。

**实验候选的处理方式**

1. 保留初次限时等待。只有定时池已等满一次、仅余一个工作线程、仍适用超时且保活不超过 10 ms 时，才启用特殊等待。
2. 在原队列锁内重新判空。队列仍有工作时，沿用按最早任务期限等待的机制。更早的任务到来时，利用队列已有的信号唤醒等待者。
3. 普通移除、取出最后一项、清空队列时，若这类等待者存在且队列已空，通知等待者。退出时在锁内撤销等待计数。返回线程池后重读策略，按当前配置开始正常空闲计时。
4. 不改变公开的限时 `poll` 或普通 `take` 的返回约定。取消和从队列移除是两件事。默认取消后仍留在队列中的任务不能直接按空队列处理。

## 一台设备上的结果

| 测试条件 | 原厂系统 | 未修改参考实现 | 候选实现 |
| --- | ---: | ---: | ---: |
| 1 核心，不允许超时 | 0.00 | 0.00 | 0.00 |
| 1 核心，允许超时 | 97.36 | 95.94 | 0.00 |
| 0 核心 | 97.27 | 96.28 | 0.00 |
| 1 核心，允许超时，显式 10 ms | 97.44 | 96.19 | 0.00 |
| 1 核心，允许超时，显式 1 s | 1.00 | 1.00 | 1.00 |

单位为单个工作线程每秒获调度次数。读取该线程自身的 `schedstat`，按两个窗口的总调度增量除以总时长。零增量只描述该观测区间，不能换算成硬件唤醒次数或电池百分比。下表聚合中间三种短超时配置。

| 指标，单位 ms | 原厂系统 | 未修改参考实现 | 候选实现 |
| --- | ---: | ---: | ---: |
| 立即任务中位数 / P95 | 0.278 / 0.423 | 0.395 / 0.727 | 0.486 / 0.906 |
| 25 ms 任务额外延迟中位数 / P95 | 0.386 / 0.719 | 0.494 / 0.697 | 0.582 / 0.981 |
| 从取消并移除远期任务到线程退出，中位数 | 7.600 | 7.283 | 11.745 |
| 新工作线程执行完最后一个普通任务到退出，中位数 | 11.035 | 11.100 | 11.249 |

候选实现用较少的定时检查换来了略高的调度和取消延迟。与之对照，直接把保活设为 1 秒时，候选组新工作线程在队列为空后约 1 秒才退出。此处的线程退出时间包含测量线程重新获得 CPU 的时间。

### 怎么测

- **原厂系统**使用设备随附的 Java 线程池。**参考与候选**基于 AOSP `android-13.0.0_r1`，将线程池、定时线程池和拒绝处理接口放在独立命名空间。为使用公开 SDK 编译，两组均移除了平台内部注解 `ReachabilitySensitive` 并导入所需的公开并发类型。使用普通 shell 在不同进程运行。预编译、类加载和执行环境可能有差异，评价算法变化请优先比较两组隔离实现。
- **顺序**为原厂、参考、候选、候选、参考、原厂。每轮轮换五种配置的创建顺序，预热 1.25 秒，观察约 6 秒，再在每个池交替提交 12 个立即任务及 12 个延迟 25 ms 的任务。720 个任务全部完成。每池预先排入的远期任务均在测试尾声移除，未执行。
- **延迟**从调用调度接口前开始计算，直到回调开始。延迟任务减去 25 ms。每组短超时配置的立即和延迟任务各 72 个，退出各 6 个。P95 按升序取第 ⌈0.95 × n⌉ 位。表中两种退出指标不混合。记录中的 `-1` 表示常驻核心不测退出。
- **回归**三种实现各通过 14 项、143 个断言，涉及取消、清空、提前插队、关闭、线程伸缩、运行时更改超时、公开阻塞和限时取任务。[回归记录](queue_stress.csv)单独保存。尚未通过系统构建、CTS、长时间压力、真实播放器和故障恢复验证。

## 本地使用

在本目录内使用 Python 3.10+。复算会检查源码与样本摘要、组别、计数和时间范围。电脑上的 Java 测试用 JDK 21，调用当前 JVM 自带的实现。

```sh
python -B verify_queue.py
java --source 11 Stress.java
```

Android 开发者也可用 JDK 21、Android SDK Platform 33 和 Build Tools 34.0.0 构建设备原生对照。脚本不会连接设备。

```sh
python -B build.py --queue --sdk "/path/to/android-sdk"
```

本次原生对照的 `QueueMeter.jar` SHA-256 为 `30e1cc9e53aafdf82c5ecafbe3d73ee0df1224831b40c2e834ae671799cec025`。DEX JAR 只用于开发测试，不能直接安装或交给升级程序。此处提供原创测试源码与三组数据，不分发厂商镜像、系统类、工程差异文件或修改后的运行库。复算可以独立核对数字，公开构建只生成原生对照组。

## English

**One distant task can keep a timed worker busy.** On one M8T V1.76 running Android 13, one-hour delayed tasks in three short-timeout configurations yielded roughly 97 dispatches per worker per second. An isolated candidate recorded zero additional dispatches in two six-second windows for each configuration. Each pool still accepted earlier work. In those configurations the median immediate delay increased from 0.395 to 0.486 ms against the isolated baseline. The median worker exit after cancellation and removal rose from 7.283 to 11.745 ms. Empty-queue exit after fresh work remained near 11 ms.

The candidate waits for the head deadline after the last eligible timed worker has timed out once. It rechecks the queue under its lock, wakes on earlier work or a transition to empty, and re-reads the idle policy before retiring. The scope is scheduled pools with a timeout at most 10 ms. A cancelled task retained in the queue still counts as pending.

The six trials used the stock platform, relocated Android 13 reference classes and a relocated candidate, in forward then reverse order. Both relocated groups omitted a platform-only annotation. All 720 measured jobs completed. The [functional tests](Stress.java) passed 143 checks per implementation. No installed app or system class was changed. These are small process-local samples, with no claims about music app speed, battery life or playback safety.

Run the commands above in this directory. Python 3.10+ recomputes measurements. JDK 21 runs the public API checks. With Android SDK 33 and Build Tools 34.0.0, the optional offline build produces the stock control only. The repository includes the original test harness and anonymous records. Modified runtime classes and engineering patches are excluded. Never send a DEX JAR to the firmware updater.
