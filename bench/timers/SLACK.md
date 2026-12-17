# 合并定时唤醒，会拖慢任务吗？

[停播自查](../THREADS.md) · [English](#english) · [Android 源码](SlackCheck.java) · [实测记录](slack.txt) · [复算](verify_slack.py)

**有些定时任务会更晚开始。** 同一台 M8T 上，一个后台线程等待一小时后才到期的任务。放宽系统计时容差后，线程获调度的次数减少，但随后插入的 25 ms 任务额外等了约 25 ms。仅改变线程池的保活时间，同样能减少空转，实测额外等待中位数只有 0.37 ms。

本实验供应用和固件开发者参考。使用者无需执行代码，也无需修改系统计时器。测试程序只管理自己创建的线程，没有修改音乐应用。

## 两个参数有什么区别

- **计时容差**（timer slack）允许内核在一定时间内合并部分超时唤醒。它影响调用线程的多种等待操作。见 [Linux PR_SET_TIMERSLACK](https://man7.org/linux/man-pages/man2/PR_SET_TIMERSLACK.2const.html)。
- **线程池保活时间**（keep-alive）决定允许超时的工作线程等多久再尝试退出。队列中还有未来任务时，最后一个线程可能反复等待。见[前次七组对照](README.md)和 [Android 定时线程池文档](https://developer.android.com/reference/java/util/concurrent/ScheduledThreadPoolExecutor)。

## 单台山灵 M8T V1.76 · Android 13

每组一个核心线程。除最后一组外均允许核心线程超时。除首行外均用 Android 线程优先级接口设置后台优先级，读回 nice 10。第二行没有显式设置容差，读取值为 50 µs。它与系统把整个应用切到后台的流程不同。

| 组 | 实际容差 | 保活 | 空闲调度 / 秒 | 单核占用 | 即时任务中位 ms | 25 ms 任务超期中位 / 最大 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base · 普通优先级 | 50 µs | 10 ms | 96.979 | 1.582% | 0.306 | 0.368 / 0.733 |
| bg · 只改优先级 | 50 µs | 10 ms | 97.973 | 1.565% | 0.370 | 0.395 / 1.211 |
| bg50us · 显式对照 | 50 µs | 10 ms | 97.816 | 1.590% | 0.423 | 0.355 / 1.544 |
| bg5ms | 5 ms | 10 ms | 71.525 | 1.407% | 0.416 | 4.086 / 5.339 |
| bg40ms | 40 ms | 10 ms | 20.792 | 0.407% | 0.362 | 24.677 / 25.741 |
| bg1s | 50 µs | 1 s | 0.999 | 0.018% | 0.351 | 0.370 / 1.295 |
| bgcore · 禁止核心超时 | 50 µs | 10 ms | 0.000 | 0.000% | 0.358 | 0.391 / 0.787 |

每轮七组同时运行，轮换创建顺序。共三轮，每轮预热 1.2 秒，空闲约 11 秒。每组每轮交替插入 12 个即时和 12 个延迟任务，504 个任务全部开始并完成。一小时任务均提前取消。计时从提交前到任务开始，减去计划延迟，含提交开销。表中 CPU 与调度率按总时长加权，延迟每类每组 36 个样本。21 个工作线程均回读了恢复后的原容差并退出。零值仅覆盖空闲采样窗。

**建议**　有权改应用代码时，优先检查自有的非实时定时线程池。评估能否保留一个核心线程并禁止核心超时，或在确需超时时先设置合理的保活时间。延长保活会增加线程驻留。要单独复测任务取消、播放、恢复和内存。不要将 40 ms 容差批量套用到界面、解码、音频或网络线程上。这里没有测到 QQ 音乐的计时容差，也没有测量续航。

### 离线复算和构建

在本目录运行。首行需要 Python 3.10+。第二行可选，需要 JDK 21、Android SDK Platform 33 和 Build Tools 34.0.0。两条命令都不会连接设备。构建会生成独立 DEX JAR，供开发者测试，不能在系统更新里安装。

```sh
python -B verify_slack.py
python -B build.py --slack --sdk "/path/to/android-sdk"
```

## English

**Coalescing timeouts can postpone real work.** The table reports timer slack, pool keep-alive, idle dispatches per second, single-core CPU, median immediate latency and median / maximum lateness for 25 ms jobs. Each group had one core worker and one distant queued task. All groups except `bgcore` allowed core timeouts. Only `base` used normal priority. Background priority alone left the observed timer slack at 50 µs in this shell control.

On one M8T running V1.76, increasing slack to 40 ms reduced dispatches but added a median 24.677 ms to scheduled jobs. A one-second pool keep-alive with 50 µs slack yielded 0.999 idle dispatches/s and 0.370 ms median lateness. Disabling core timeout with one worker produced no measured dispatches during the idle windows. Longer retention can cost memory.

Three rounds ran seven pools concurrently with rotated creation order, 1.2 s warmup, about 11 s idle and 12 alternating pairs of jobs per pool. All 504 jobs completed. The 21 disposable workers restored their original slack before exiting. Nothing was applied to other processes. This does not measure playback, energy use or another app’s timer settings. Never apply these values indiscriminately to real-time or UI work.

Use the offline commands above to verify the data or build the optional Android 13 DEX JAR. The control runs as a regular shell process, with no installation. The device copy was removed after testing.
