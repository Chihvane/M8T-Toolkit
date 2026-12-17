# Android 13 定时线程池 · M8T 实测

[English](#english) · [复算脚本](verify.py) · [Android 源码](TimerCheck.java) · [空闲数据](idle.csv) · [任务数据](jobs.csv) · [系统计时容差对照 / Timer slack](SLACK.md)

**这是给应用和系统开发者的实验。** 日常排查请用[只读自查](../../adb/CHECK.md)。本实验只测独立程序里的线程池。运行它不会更改已安装应用、Android 的定时器或固件。

[后续实验 · 远期任务与空队列](QUEUE.md)　复查最后一个工作线程的等待、取消和实际退出时间。Includes an isolated candidate, timing data and public API regression tests.

[每秒有一次真实回调时](PULSE.md) · [应用开发库 / Session Timers AAR](../../session-timers/README.md) · [Periodic tasks on stock Android](PULSE.md#english)

## 为什么空队列和延时队列要分开测

当一个任务将在一小时后到期，线程池仍有工作要保留。[Android 13 的定时线程池实现](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ScheduledThreadPoolExecutor.java#436)把默认保活时间设为 10 ms。[取任务逻辑](https://android.googlesource.com/platform/libcore/+/android-13.0.0_r1/ojluni/src/main/java/java/util/concurrent/ThreadPoolExecutor.java#1051)决定了哪些工作线程要限时等待。核心数为 0 或允许核心超时时，最后的工作线程可能不断轮询尚未到期的任务。

## 结果

单台山灵 M8T，Android 13，固件 1.76。使用普通调试身份，在播放器上同时建立七个独立线程池，轮换创建顺序。每池仅一个工作线程，排入一小时后到期的任务。预热 1.2 秒，每轮空闲约 11 秒，共三轮。下表每行按该线程的实际总采样时间计算。任务响应列为各 36 次的最大值。

| 组别 | 核心数 | 核心超时 | 保活 | 每秒获调度 | 单核占用 | 立即任务 ms | 25 ms 任务额外延迟 ms |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| normal | 1 | 关 | 默认 | 0.00 | 0.000% | 1.231 | 0.716 |
| expire | 1 | 开 | 默认 | 96.51 | 1.776% | 0.751 | 0.742 |
| zero | 0 | 关 | 默认 | 96.59 | 1.791% | 0.836 | 1.119 |
| expire1s | 1 | 开 | 1 s | 1.00 | 0.020% | 1.090 | 1.130 |
| zero1s | 0 | 关 | 1 s | 1.00 | 0.019% | 0.657 | 0.847 |
| expire10s | 1 | 开 | 10 s | 0.09 | 0.002% | 2.178 | 0.752 |
| explicit10ms | 1 | 开 | 显式 10 ms | 96.77 | 1.798% | 0.679 | 0.801 |

每轮空闲测量后，交替追加立即任务和 25 ms 后执行的任务，每池各 12 个。504 个均完成。一小时任务均在到期前取消，未执行。延迟从调用调度接口前计到任务刚开始执行，包含提交开销。全部线程池均正常关闭。

**给开发者的建议**　优先保留至少一个核心线程和默认的核心超时策略。确有回收要求时，在排入任务前显式配置保活时间并对照验证。延长保活可能让空闲线程驻留更久。不要把计时器的保活时间当成播放缓冲、定时任务的间隔或音频时延。参见 [Android API 说明](https://developer.android.com/reference/java/util/concurrent/ScheduledThreadPoolExecutor)。

```java
ScheduledThreadPoolExecutor timers = new ScheduledThreadPoolExecutor(1);
// Optional for an application that requires idle core threads to expire.
timers.setKeepAliveTime(1, TimeUnit.SECONDS);
timers.allowCoreThreadTimeOut(true);
// Schedule work here. Shut down the pool when its owner is done.
```

这组数据只涉及标准 Java 计时器。其他进程中相似的调度频率不能证明相同的调用路径。没有测量续航、音频丢帧、应用启动提速或固件改动后的行为。使用 shell 的工作线程与常规应用的调度环境也可能不同。

## 复核

在本目录运行。只用 Python 3.10 或更新版本即可复算，第二条命令仅用于开发者构建。参考工具链为 JDK 21、Android SDK Platform 33 和 Build-Tools 34.0.0，替换为本机 SDK 路径。

```sh
python -B verify.py
python -B build.py --sdk "/path/to/android-sdk"
```

构建生成含 classes.dex 的 TimerCheck.jar，已存在同名文件时会停止。参考 SHA-256 为 `94307702545b3ad24f24a6119817304bce10871753859062d36d97f5b4bc6501`。脚本不连接设备。JAR 是开发者测试程序，不能安装或用于本地升级。实机基准使用独立调试目录、普通 shell UID 2000 和 app_process，并在核对后删除本次文件。屏幕在开头和结束均熄灭，无活动音频。测试由开发者在空闲样机上进行。

## English

This developer benchmark measures a standalone Android 13 shell process on one M8T running firmware 1.76. For routine troubleshooting use the [read-only check](../../adb/CHECK.md#english).

Seven pools were run concurrently for three rounds, rotating creation order. One worker in each pool had a one-hour task pending. A 1.2 second warm-up preceded each idle sample of approximately 11 seconds. The table gives core size, core expiry, keep-alive, dispatches per second, percent of one CPU core, worst immediate start time and worst excess delay for a 25 ms job. Each job type had 36 observations per row. The timer starts just before submission. All 504 short jobs completed and all distant jobs were cancelled before execution.

With core expiry enabled, switching from the 10 ms default to one second reduced the test worker’s idle dispatch rate from 96.51/s to about 1/s. A normal one-core pool without core expiry recorded no idle dispatches. Prefer the normal policy. If expiry is required, configure the interval before queueing work and check the trade-off in thread lifetime. These results do not identify the cause of another app’s CPU usage or predict system speed, playback stability or battery life.

Use Python 3.10+ to run `python -B verify.py` in this directory. The verifier checks the source and data digests, group settings, coverage and durations. It also reports the median, nearest-rank P95 and maximum. The optional offline build above uses JDK 21, Android SDK Platform 33 and Build-Tools 34.0.0. It creates a DEX JAR for developer testing. Neither Python command contacts the player. The on-device run used app_process with ordinary shell privileges and an isolated temporary directory. The test file and directory were removed. Do not use a JAR as a firmware update.
