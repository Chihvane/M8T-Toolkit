# 滑动时主线程跑在哪一簇 CPU 上？

[滑动检查](SCROLL.md) · [English](#english) · [本机采样逻辑](cluster.py) · [匿名数据](../docs/measurements/pacing.csv) · [离线复算](../docs/measurements/pacing_check.py)

**先测实际使用的应用。** 同一台 M8T 的系统设置和音乐应用，主线程运行位置差别很大。只测设置页可能会高估播放器对小核的依赖。

## 在自己的 M8T 上复测

下载[预览分支源码](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip)，按[准备步骤](SCROLL.md)从电脑连接一台已授权的山灵 M8T。需要固件 1.76、Android 13、主用户、Python 3.10+ 和 Android Platform-Tools。已发行的 ZIP 不含新增的 `--cpu` 选项。

```sh
python -B -X utf8 bench/app_window.py com.android.settings --scroll --cpu
python -B -X utf8 bench/app_window.py com.apple.android.music --scroll --cpu
python -B -X utf8 bench/app_window.py com.tencent.qqmusic --scroll --cpu
```

每次选择一个应用。打开音乐应用可能续播，请先安全放好耳机和音响，停止播放。停在已经加载完成的静止长列表，按提示连续滑动一次。尽量在同一位置、相同方向和速度下重复三次。完成后可关闭 USB 调试。脚本只读，不安装应用、不操作屏幕、不修改调度、音量或网络，不上传结果。

| 读数 | 怎么用 |
| --- | --- |
| 主线程运行时间、等待调度时间 | 比较同一应用、同一页面的不同测试。等待调度不包括全部锁等待、网络和磁盘耗时。 |
| 小核和大核运行计数 | 核对是否实际使用了大核。按主线程各频率档计数的增量汇总。各档有取整误差，总数小于 16 时省略比例。零值不能排除短时运行。 |
| 计划绘制到显示的时间 | 比较连续刷新时的显示滞后。计时起点在绘制链路内，无法量出手指触屏到显示的完整时间。 |
| CPU 计数不可用 | 身份变化、权限限制或频率表不同都可能导致拒绝。仍会单独验证显示帧。 |

CPU 统计覆盖整段操作窗口，包含手势前后的少量额外时间。只读所选主进程的主线程。渲染线程和播放进程另计。显示数据只用前 41 个匹配帧。两个时间范围不同，不能逐帧归因。不要因为小核占比高就绑定大核。

## 单台 M8T V1.76 的对照

从系统设置首页上下交替滑动 16 次，每次输入持续约 420 ms。每组向上、向下各 4 次。A 为默认，B 为临时请求 Android [固定性能基准模式](https://developer.android.com/games/optimize/adpf/fixed-performance-mode)，顺序为 `ABBA BAAB BAAB ABBA`。每次 B 都记录到请求和关闭命令成功。公开脚本不发送这些命令。

| 指标 | A 默认 | B 临时请求 |
| --- | ---: | ---: |
| 首帧计划起点至 SwapBuffers，中位数 | 13.49 ms | 15.14 ms |
| 首帧计划起点至实际显示，中位数 | 32.43 ms | 48.87 ms |
| 首帧计划起点至实际显示超过 40 ms | 3/8 | 6/8 |
| 首帧超时 | 8/8 | 8/8 |
| 41 帧窗口内超时帧 | 9/328 | 9/328 |
| 相邻显示间隔超过 25 ms | 2/320 | 1/320 |
| 主线程小核 / 大核计数 | 145 / 1 | 155 / 1 |

**没有证据支持把固定性能请求常开。** 两组的超时帧数相同。显示时间常集中在约 32 或 49 ms，样本小，分组中位数不能预测下一次手势。两次超长间隔出现在滑动尾段，可能包含列表停止刷新，不能算成持续移动中的停顿。

另用短时采样器每 12.5 ms 读取 CPU 策略和 GPU 节点。每轮约 2.24 秒、180 个点，覆盖输入前后。16 轮的两个 CPU 簇在各自窗口内都出现多个策略频率，GPU 读数均为 320 MHz。与 GPU 驻留计数交叉核对，其他档位均无增量。采样器每轮消耗约 97 ms 线程 CPU，也可能影响结果。[Linux CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) 的策略读数未必等于芯片实际运行频率。这里只能说明观察窗口内没有看到恒定的 CPU 策略频率。

**不同应用的旧数据单独看。** 同一台机器在此前的滑动测试中，Apple Music 主线程的大核计数为 117/119，QQ 音乐为 172/176，系统设置为 0/132。这些样本的负载与页面不同，没有开关对照，不能把系统设置表格里的差异当成音乐应用的收益。也不能用滑动结果解释冷启动的全部卡顿。

## English

Use the preview source and add `--cpu` to the [manual scroll check](SCROLL.md#english). The commands above need Python 3.10+, Platform-Tools and one authorized M8T running stock V1.76, Android 13, primary user. Guard against autoplay, pause the player and choose a static long list. The tool performs no input, scheduling changes, app installation or uploads.

Main-thread CPU runtime, runnable wait and frequency-bin tick deltas cover the entire sample window. Frame statistics cover the first 41 matched presentations. Per-bin rounding can hide short runs. Shares are omitted below 16 total ticks. Process changes or incompatible counters invalidate CPU results independently of the frame checks.

In the separate Settings experiment, eight default and eight temporary fixed-performance requests produced nine late frames each out of 328. Each group included four gestures in each direction. The median intended-to-present time for the first frame was 32.43 ms by default and 48.87 ms with the request. Both clusters still reported multiple policy frequencies within each sampling window. This small sample does not establish a general slowdown or speedup. The public command never enables that mode. Prior music app samples ran mostly on the big cluster, unlike Settings.

## 离线复算 / Offline verification

```sh
python -B docs/measurements/pacing_check.py
python -B -m unittest discover -s bench -p "test*.py"
```

The CSV contains gesture-level summaries only. Times are milliseconds, policy values are kHz. `samples41` counts samples from the first intended frame to presentation of frame 41. Frequency ranges cover the full sampler window. GPU residency deltas span the surrounding reads. No per-device identifiers or raw activity logs are included.
