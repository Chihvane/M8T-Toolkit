# Session Timers 0.1.0 · Android 应用开发库

[English](#english) · [实测与边界](../bench/timers/PULSE.md) · [源码](SessionTimers.java) · [MIT](../LICENSE)

**面向能修改应用源码的开发者。** 需要 Android 13 / API 33 或更高版本。本库提供一条串行定时队列，适用于页面或功能开启期间的轻量维护任务。它不会接管其他应用、替换系统库或提供后台保活。M8T 使用者请直接看[停播后自查](../bench/THREADS.md)。AAR 不能点按安装，也不能交给固件升级程序。

## 什么时候用

- 你的应用有自己的定时线程池，工作通常相隔数百毫秒以上。队列中有尚未到期的任务时，最后一条线程仍以短超时反复获取任务。先在你的应用中确认调用栈、等待时间与任务量。
- 每个独立功能在运行期间可以复用同一条线程，退出时允许取消未来任务。队列空时也要保留工作线程，直到所有者调用 `shutdown()`。不要按任务、歌曲或每个列表项创建线程池。
- 对于实时音频、解码、必须并发、不能丢失的传输或需要跨进程重启的任务，请保留原有专用机制。一个慢回调会延迟同队列中的其他工作。周期回调抛出未处理异常会阻止后续执行。

## 构建和接入

在本目录执行。使用 Python 3.10+、JDK 21。无网络依赖，已有输出文件不会被覆盖。构建会提取 AAR 内的 `classes.jar`，编译并运行独立的[生命周期测试](SessionTimersTest.java)。清单只声明包名和最低 SDK。无需额外权限，无服务、广播接收器、原生库或外部依赖。

```sh
python -B build.py
```

将生成的 `session-timers-0.1.0.aar` 复制到 Android 应用模块的 `libs/`，在该模块的 `build.gradle.kts` 中声明本地依赖。也可在 MIT 许可下直接采用单个 Java 源文件，保留许可。两种方式选一种。

```kotlin
dependencies {
    implementation(files("libs/session-timers-0.1.0.aar"))
}
```

以下示例由应用创建并持有，每次会话复用一个实例。结束会话时调用 `close()`。若任务有 UI 更新，应交由主线程处理，并确认页面仍有效。

```java
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import org.m8tcommunity.timers.SessionTimers;

final class Maintenance implements AutoCloseable {
    private final ScheduledExecutorService queue = SessionTimers.open();
    private final ScheduledFuture<?> work;

    Maintenance(Runnable task) {
        work = queue.scheduleWithFixedDelay(task, 1, 1, TimeUnit.SECONDS);
    }

    @Override public void close() {
        work.cancel(false);
        queue.shutdown();
    }
}
```

关闭后不再接受提交。尚未到期的任务会取消，已运行的回调可能继续到正常返回。不要在 UI 线程上等待退出。测试采用固定频率，示例采用任务完成后再等一秒，按产品时序选择。回滚时在功能边界结束现有队列，恢复原实现，移除依赖并重新构建应用。不能通过移除 AAR 恢复已丢弃的任务。

## 验证

- 单台 M8T V1.76，四轮 900 / 1100 ms 定时实验，24 次计入统计的回调各自对应一组对照。每条测试线程的单核占用由 1.884% 降至 0.027%，迟到上界的 P95 由 0.584 ms 增至 0.781 ms。尚未验证流媒体应用的实际收益。请检查[数据与复算](../bench/timers/PULSE.md)。
- 可选生成独立的 Android 13 探针。另需 Android SDK Platform 33 与 Build Tools 34.0.0。脚本不连接设备，两条构建命令使用不同输出名。探针只读自身线程的计数，不包含在 AAR 中。

```sh
python -B build.py --sdk "/path/to/android-sdk" --probe SessionProbe.jar --output tested.aar
```

本次以 Temurin 21.0.11 构建的 AAR SHA-256 为 `22ca506b13c55852fd481c47b147737bb9ae6a243609d71e456ebc6efc47d5d5`。已核对归档、主机测试以及从 AAR 导出代码的 Android 13 DEX 执行。尚未验证具体宿主项目的 Gradle 合并、R8 或产品升级流程。

## English

Session Timers is an MIT-licensed application library for Android 13+ developers. Use one queue per bounded session for short serial maintenance tasks. One worker stays available once started, even while the queue is empty. Share it and call `shutdown()` at the lifecycle boundary. Shutdown discards future work. Running callbacks can finish. Uncaught errors can stop a periodic task. Keep audio timing, decoding, critical transfers and persistent jobs on their existing mechanisms.

Build with Python 3.10+ and JDK 21 using the commands above. Add the locally built AAR to your app module or include the source and license. The example uses fixed delay. The benchmark uses fixed rate. No additional permissions or third-party dependencies are required. To roll back, end the session, restore the old code, remove the dependency and rebuild. Test your own Gradle, shrinking and release configuration.

The optional DEX consumer tests the packaged class and measures its own workers. The original tests ran on one M8T. See [results and timing costs](../bench/timers/PULSE.md#english). The library cannot patch installed players. Neither the AAR nor the DEX test is an installer or OTA.

[Android AAR format](https://developer.android.com/studio/projects/android-library#aar-contents) · [ScheduledThreadPoolExecutor](https://developer.android.com/reference/java/util/concurrent/ScheduledThreadPoolExecutor)
