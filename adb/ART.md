# M8T 单应用画像优化 / Single-app ART request

[项目 / Project](../README.md) · [ADB](README.md) · [脚本 / Script](art.sh) · [模拟测试 / Tests](test_art.py)

## 中文

默认 `check` 只读取下表中的应用版本和编译档位。工具仅接受山灵 M8T、固件 1.76、Android 13 SDK 33、用户 0、普通 ADB shell UID 2000。无需 root。没有整机编译入口。已经使用 `speed-profile` 或 `speed` 的应用会保持原状。

使用可信的 Android SDK Platform-Tools，电脑只连接一台已确认调试授权的 M8T。先在工具包的 `adb` 目录打开 **Windows 命令提示符 cmd.exe** 或 macOS/Linux 终端。以下输入重定向语法不适用于 PowerShell，可在 PowerShell 先输入 `cmd.exe`。

```sh
adb -d shell -T sh -s -- check < art.sh
```

### 可选操作

仅当你选择的应用显示 `ART=verify`，并愿意接受编译文件变化时，才执行下一条示例。请先正常使用应用几次，再等它自然退出，确认没有播放、下载、安装或系统更新。其他应用请手动把示例中的包名替换为表中的一个完整包名。不要同时发起其他维护操作，运行期间不要打开应用或断开 USB。

```sh
adb -d shell -T sh -s -- optimize com.spotify.music < art.sh
```

| 应用 / App | 固定包名 / Exact package |
|---|---|
| Apple Music | `com.apple.android.music` |
| Apple Music Classical | `com.apple.android.music.classical` |
| TIDAL | `com.aspiro.tidal` |
| Spotify | `com.spotify.music` |
| 酷狗蝰蛇 / Kugou Viper | `com.kugou.viper` |
| 山灵音乐 / Shanling Music | `com.shanling.MusicApp` |
| QQ 音乐标准版 / QQ Music | `com.tencent.qqmusic` |
| QQ 音乐简洁版 / QQ Music Lite | `com.tencent.freemusic` |

### 条件与结果

- 脚本两次检查应用版本、版本码、更新记录、用户、UID、主安装包及代码分包的 ART 记录，间隔约两秒。仅当每条可识别的编译记录均为 `verify`，且目标 UID、包名和子进程均未运行时才继续。其他用户也安装、档位混杂、信息不全或格式不匹配时会拒绝。检查结果为“未安装或信息不完整”时，请勿据此认定应用已卸载。
- 本工具选择的保守阈值为系统温控等级 0，机身与电池读数各 5–35 ℃，电量至少 40%，可用内存至少 1.5 GiB，数据分区可用空间至少 5 GiB。检测到播放、媒体会话忙、安装会话活动、安装器未进入空缓存状态或编译进程忙时中断。仅在系统报告 `19 (CACHED_EMPTY)` 且无活动安装会话时允许缓存安装器。快照无法消除检查与执行之间的竞态，也不能检测所有下载、直接音频或厂商私有服务。
- 只向 [Android 13 包管理器](https://android.googlesource.com/platform/frameworks/base/+/android-13.0.0_r1/services/core/java/com/android/server/pm/PackageManagerShellCommand.java)请求一次 `cmd package compile -m speed-profile --check-prof true <package>`。不加 `-f`，不清除画像或应用数据，不读取私有文件，不传入或替换 APK、DM 文件，不退出应用或更改系统属性。Android 自行决定能否使用现有画像，可能合并画像、跳过或重新生成编译文件。首次执行可能增加 CPU、温度和磁盘占用。
- `VERIFIED` 表示包版本与安装信息核对一致，回读为 `speed-profile`。这不能证明运行速度提高。`SKIPPED` 表示系统返回成功但回读仍为 `verify`，可能没有可用画像。无法从档位确认具体原因或证明文件完全未变。`STOP` 表示检查或执行失败，不会重试。若已发出请求后中断，请保持连接、等系统空闲后再用 `check`。不要反复尝试编译。
- **不能保证回滚**。原编译文件、画像内容和触发记录不能逐字节恢复。脚本不提供强制重编译、降档或清数据的撤回命令。若必须完全可逆，仅使用 `check`。脚本不会上传或保存系统日志、进程号、媒体内容或更新时刻。ADB 自身可能在电脑上生成调试密钥。

## English

Use a trusted Android SDK Platform-Tools installation and one authorized USB player. This script accepts only Shanling M8T firmware 1.76, Android 13 API 33, Android user 0 and ordinary ADB shell UID 2000. Run the commands above from the toolkit's `adb` directory using Windows **cmd.exe** or a macOS/Linux shell. The default `check` reports only the eight listed packages. An unverified entry can mean absence or incomplete metadata.

The optional `optimize` example submits one request for Spotify. Substitute exactly one listed package. Use the app normally first to let Android collect profiles. Wait for a normal exit and an idle device. Keep USB connected and avoid playback, downloads, installation, updates or concurrent maintenance. No app is stopped automatically. Existing `speed-profile`, `speed`, mixed or unrecognized states are left alone.

Two preflight checks, about two seconds apart, require all reported primary APK and code-split compiler records to be `verify`, stable package identity, no target process, no active playback or install session, and no detected competing compilation. A resident installer is accepted only in UID state `19 (CACHED_EMPTY)` with no active install session. Tool thresholds require thermal status 0, skin and battery sensors at 5–35 °C, battery at least 40%, available memory at least 1.5 GiB and free data space at least 5 GiB. Snapshots cannot prevent races or detect every vendor audio path or download.

Android decides whether profiles are usable. The script submits one non-forced [package manager request](https://android.googlesource.com/platform/frameworks/base/+/android-13.0.0_r1/services/core/java/com/android/server/pm/PackageManagerShellCommand.java) and rechecks package identity and compiler state. It does not clear profiles or user data, access private files, replace APK or DM files, alter firmware, or export logs. Compilation can use CPU and storage, increase temperature and change profiles or compiled files.

- **VERIFIED** means all rechecked compiler records report `speed-profile`. Performance improvement remains unmeasured.
- **SKIPPED** means success with no observed promotion from `verify`. An eligible profile may be absent. Artifact changes and the actual cause are unknown.
- **STOP** means a guard or operation failed. The script does not retry. If interrupted after submission, wait for idle and use `check` again.

**Exact rollback is unavailable.** Use only `check` if you must preserve original compilation artifacts and profile state. This tool provides no force, reset or batch mode.

## 有基准画像时为什么还会显示 `verify`？

`check` 查看的是 Android 当前报告的编译档位。APK 里的 `assets/dexopt/baseline.prof` 提供开发者选定的优化目标。两者可以同时存在。仅凭文件存在不能确定系统是否已经读取、合并或使用了它。

一例 Spotify 9.1.4.1171 测试中，应用尚未首次启动。单次非强制请求成功返回，前后均显示 `verify`。后续单独检查同版本基础 APK，内置基准画像的 8 条 DEX 记录都能与压缩包目录里的相应 CRC-32 匹配。基础 APK 共 9 个 DEX，画像可以只覆盖其中一部分。校验值吻合只能说明这部分记录能对应，无法说明未编译的具体原因，或证明安装包可信。检查没有打开应用或重装。以上是一次开发测试，公开的 `check` 不解析 APK。

| 文件 | 适用范围 |
| --- | --- |
| `.apk` | 在安卓上安装工具或应用，受各自权限限制 |
| `.dm` | 与特定应用安装包配套的 DEX 元数据，可用于安装时提供编译画像。无法在系统更新中单独安装 |
| 山灵官方固件 ZIP | 按[原厂升级指南](../docs/UPDATE.md)操作。升级与应用画像分开验证 |

不建议为了切换编译档位替换第三方安装包，或把其他版本的 `.dm` 搬到本机。遇到 `SKIPPED`，可在日常使用后先用 `check` 复查。参阅 [Android 基准画像指南](https://developer.android.com/topic/performance/baselineprofiles/overview)和[安装包与 DEX 元数据的配对示例](https://developer.android.com/topic/performance/baselineprofiles/manually-create-measure)。

### Bundled profiles and compiler status

An APK can ship a baseline profile while Android reports `verify`. In a Spotify 9.1.4.1171 example before first launch, one non-forced request returned success with no observed promotion. In a separate inspection, all eight profile records matched corresponding base APK ZIP CRCs. The base contained nine DEX files. Coverage may be partial. This checks correspondence only and establishes neither trust, actual compilation nor a reason for the skipped promotion. The public `check` does not parse APKs.

A `.dm` file is [DEX metadata paired with an app package](https://developer.android.com/topic/performance/baselineprofiles/manually-create-measure). Keep it specific to the intended build. Use the APK for the app, and only the vendor’s [official update](../docs/UPDATE.md) for firmware. After a skipped request, consider checking again after normal use instead of reinstalling.

## 离线测试 / Offline tests

Python 3.10+，Windows 需 Git for Windows，其他系统使用 POSIX shell 和 awk。模拟设备输出，不运行 ADB。

Python 3.10+ with Git for Windows or a POSIX shell and awk. Synthetic tests do not invoke ADB.

```sh
python -B test_art.py
```
