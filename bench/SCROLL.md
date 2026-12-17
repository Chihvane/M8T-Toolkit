# 滑动时的显示间隔 · M8T

[English](#english) · [系统调校](../docs/SYSTEM.md) · [匿名记录](../docs/measurements/present.csv) · [离线复算](../docs/measurements/scroll_check.py)

**适合排查列表起滑慢或滑动不均匀。** 在原有 `app_window.py` 命令后加 `--scroll`，对照应用绘制统计和 Android 合成器的实际显示记录。无需安装新 APK，工具不会切换管线或操作屏幕。此功能随 beta.2 电脑工具包和预览分支源码提供。

**预览分支新增**　加上 `--cpu` 可同时查看主线程在两簇 CPU 上的运行计数和等待时间。见[操作示例、单机对照和局限](PACING.md)。

## 使用方法

1. 下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)并解压。电脑准备 Python 3.10+ 和可信的 [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)。USB 调试只连接一台已授权的山灵 M8T，Android 13、固件 V1.76、主用户。
2. 在源码目录运行下方命令。可用 `--adb` 指定 adb 完整路径。建议先测系统设置，再从 `--help` 选择实际使用的应用。
3. 打开音乐应用可能自动续播。请先安置好耳机或音响，确认停播，进入已加载的长列表，避开动态封面、播放计时、弹窗和滚动广告。准备好后按电脑回车。
4. 看到提示后立即连续滑动约一秒，停手并保持亮屏。对比时在同一个页面和位置重复几次。测试完成无需恢复系统参数。可关闭 USB 调试。

```sh
python bench/app_window.py com.android.settings --scroll
python bench/app_window.py com.tencent.qqmusic --scroll
python bench/app_window.py --help
```

| 读数 | 如何判断 |
| --- | --- |
| 前 40 个显示间隔中超过 25 ms 的次数 | 60 Hz 屏幕上有些相邻画面相隔更久。手指停下、应用短时不刷新也能产生长间隔。 |
| 应用计划起点也超过 25 ms | 核查列表是否还在移动、应用是否持续提交画面。单靠此项无法判断 CPU、GPU 或调度是根因。 |
| 首个匹配帧和应用超时数 | 首帧常超时而后面稳定，优先调查开始滑动时的准备工作。比较分母，仅统计有有效截止时间的帧。 |
| 计划绘制到显示、到绘制完成 | 同一段的两个中位数。连续画面即使间隔均匀，也可能整体晚显示一个刷新周期。无法据此推导触摸到屏幕的总延迟。 |

**若本轮被拒绝**，先关浮窗，等列表静止，再做一次短而连贯的滑动。读不到图层、多个窗口、时钟重叠不足、帧缺失、短列表和应用自定义渲染都可能使这项检查不可用。避免反复触发播放。也可改用[启动历史](LAUNCH.md)或[停播 CPU 检查](IDLE.md)。

## 实测结果

同一台 M8T、系统设置首页、1080 × 2160、动画均关闭，联网、停播、USB 供电。每次冷启动后分别上滑和下滑两轮，每个动作 420 ms。两项独立对照均已恢复默认。表内为每次启动或每次滑动的统计量中位数，计数列取总和。

| 实验与条件 | 启动次数 | 启动 ms | 计划到绘制完成 ms | 计划到显示 ms | 显示间隔 >25 ms | 首帧超时 | 全部超时 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 管线 G 默认 OpenGL | 4 | 547 | 21.48 | 49.04 | 1/640 | 15/15 | 16/655 |
| 管线 V Vulkan | 4 | 599 | 12.95 | 32.34 | 4/640 | 12/16 | 14/656 |
| 重绘 G 默认 | 2 | 539 | 21.59 | 49.04 | 1/320 | 7/8 | 10/328 |
| 重绘 F 请求关闭局部更新 | 2 | 543 | 14.04 | 32.34 | 2/320 | 8/8 | 8/328 |

**先检查时间预算。** 默认管线下，16 个超时帧中有 15 个是每段首帧。首帧预算的中位数约 16.67 ms，后续为 33.38 ms，绘制耗时分别约 23.37 和 21.48 ms。后续指标先按每次手势取中位数，再对各次取中位数。首帧预算较短也会让超时集中，不能仅凭首帧超时次数断定 CPU 唤醒慢。

**建议保留默认渲染设置。** 两种管线都出现过约 32 和 49 ms 的显示耗时。同一轮有 16 次滑动，中位显示耗时超过 40 ms 的，默认有 9 次，Vulkan 有 6 次。Vulkan 启动中位数增加了 52 ms。4 个长显示间隔中有 3 个的应用计划时间已经相隔超过 25 ms。重绘实验中默认组还出现过一次 183.81 ms 的间隔，前后计划起点本身相隔约 183.79 ms，不能确定期间列表是否仍需绘制。各项都没有证实音乐应用提速、音质改善或续航变化。

<details>
<summary>核对方法和边界</summary>

- 管线顺序 G V V G V G G V，单独重开一次核对恢复，不计入对照。渲染管线按每个进程 `gfxinfo` 的实际读数核对。重绘顺序 G F F G，全程 OpenGL。F 只确认启动时 [HWUI 局部更新属性](https://android.googlesource.com/platform/frameworks/base/+/HEAD/libs/hwui/Properties.h)回读关闭，没有独立确认驱动最终的重绘范围。
- 读取 [SurfaceFlinger 时间列](https://android.googlesource.com/platform/frameworks/native/+/master/services/surfaceflinger/FrameTracker.cpp)中的 actualPresentTime，按纳秒精确匹配应用的 DisplayPresentTime。前 41 条连续记录形成 40 个显示间隔。以 IntendedVsync 为起点，分别计算到 FrameCompleted 和 DisplayPresentTime 的时间。[绘制完成和实际显示的含义](https://perfetto.dev/docs/data-sources/frametimeline)不同。超时按 FrameCompleted 晚于 FrameDeadline 统计。G 组一条截止时间为无效占位值，显示时间仍有效。P95 取排序后第 ⌈0.95 × n⌉ 项。
- 本地现场验证由独立脚本在系统设置页模拟手势。外部复测工具只读。参考实验保存了过滤后的图层和应用时间，公开数据仅含统计值。公开工具另检查起始页面静止、图层编号和原始记录内部空缺，这些无法通过历史过滤样本完整重建。其他应用只能在兼容窗口上尝试。
- CSV 每行是一次手势。相同实验与区块的冷启动、第一张可见帧耗时、启动期主线程可运行等待、系统 I/O 压力读数重复四行。`first_late=-1` 表示首帧无可用截止时间，该行 first_budget_ms 以 0 占位。`spaced` 是长显示间隔中同时有长计划起点间隔的次数。不可把连续帧视为独立样本。

</details>

## English

For an optional main-thread breakdown, use `--scroll --cpu` from the preview branch. See [CPU clusters and the fixed-performance experiment](PACING.md#english).

Run `python bench/app_window.py com.android.settings --scroll` from the preview source checkout with Python 3.10+, Android Platform Tools and one USB-authorized M8T on Android 13, firmware 1.76, primary user. Use `--help` for the package list. The live prompts are in Chinese.

Put headphones and speakers in a safe state before opening players that may resume audio. Stop playback and leave a static, long list in the foreground. Press Enter on the computer. At the prompt, scroll continuously for about one second, then keep the screen on. Avoid animated covers, overlays and popups. Repeat on the same page. A rotating banner, moving timer, incompatible window, short gesture or missing history can invalidate a sample.

The check reads device properties, foreground package, window rendering times and layer timestamps. It sends no input and writes no settings, recordings or raw logs. Do not share raw ADB output. Turn USB debugging off afterwards if appropriate.

The first 41 consecutive matching timestamps yield 40 presentation intervals. Gaps over 25 ms can include intentional pauses. The tool also counts how often the scheduled starts were already spaced over 25 ms apart. Time from intended vsync to display excludes input handling before the scheduled frame. Completion deadlines and display cadence measure different events.

**Keep the default renderer.** In the Settings crossover, default OpenGL and Vulkan had median cold starts of 547 and 599 ms. Their respective counts of long presentation gaps were 1 and 4 in 640 intervals. Median scheduled-to-display time was 49.04 and 32.34 ms, with both values seen on each pipeline. Of 16 OpenGL deadline misses, 15 were first matched frames. One first deadline was unavailable. The median first budget was 16.67 ms versus 33.38 ms for subsequent frames, computed using per-gesture medians. Median work was 23.37 versus 21.48 ms. The shorter first budget can also explain clustered misses. These counts alone cannot isolate CPU wakeup latency. A separate request to disable partial updates also failed to improve both primary metrics. Driver damage regions were not independently verified. One device, small sample, no claim about players or battery life.

## 离线复算 · Offline checks

```sh
python -B bench/test_present.py
python -B docs/measurements/scroll_check.py
```
