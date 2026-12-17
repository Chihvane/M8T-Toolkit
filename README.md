# M8T Toolkit · 山灵 M8T 流畅助手

**保留 QQ 音乐标准版，减少回桌面和短时切回时的等待。** 这是独立社区项目，支持离线检查、手动调校、可撤销的动画调整和复测。参考设备为 Shanling M8T · Android 13 · 固件 1.76。无需 Root。请勿把下载文件交给系统升级程序。

[下载 1.0.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.0.0) · [验证与限制](docs/EVIDENCE.md) · [电脑操作与恢复](adb/README.md) · [帧检测](bench/README.md) · [English](#english)

## 选一个入口

| 目的 | 下载与操作 | 改动范围 |
| --- | --- | --- |
| 在播放器上检查 | [签名 APK](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.0.0/M8T-Toolkit-1.0.0.apk) | 本地读版本及动画值。手动记录、查看步骤、打开系统设置。 |
| 用电脑诊断或调整 | [工具包 ZIP](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.0.0/M8T-Toolkit-1.0.0.zip) | 含同一份 APK、脚本、源码与测试。默认只读，安装 APK 可选。 |
| 核对下载 | [SHA256SUMS.txt](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.0.0/SHA256SUMS.txt) | Windows 可用 `Get-FileHash .\M8T-Toolkit-1.0.0.apk -Algorithm SHA256`。 |

### 先做三件事

1. **保留任务。** 保留 QQ 音乐标准版和当前布局。短时间要切回时先回到 QQ 首页，按系统 Home，保留任务卡片。该版系统桌面划掉卡片或清理全部可能强停应用。长期闲置时保留播放服务可能增加耗电。
2. **按症状检查桌面。** 如果回桌面卡顿，检查各页的 Apple Music「最近播放」大列表（通常 4×3）。有才考虑长按外缘拖到「移除」，保留 4×1 播放控件，避开「卸载」。恢复时长按桌面空白处，从小组件重新添加。空页和原位置可能变化。
3. **比较动画。** 在助手「概览」记下原值。若已经启用开发者选项，可手动关闭窗口动画、过渡动画和动画程序时长缩放。返回助手核对读数。可按原值逐项恢复。这会改变全系统的过渡效果。

用播放器文件管理器打开 APK，核对来源后按系统提示安装。若临时允许这个来源安装应用，用完可恢复原权限。助手没有申请 Android 权限，不联网，不读取曲库或账号，不启动音乐应用。卸载会删除助手内的原值笔记，手动和电脑端的改动需要分别恢复。助手的笔记与电脑脚本备份彼此独立。

### 电脑端

使用可信电脑和 Google [SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools)。解压工具包，将官方 `platform-tools` 目录放在 `Run-M8T.cmd` 旁，或加入 PATH。只接一台 M8T，开启 USB 调试并在设备上核对电脑授权。双击 Windows 入口默认只读。PowerShell 进入解压目录后可逐条运行下列命令。

```powershell
.\Run-M8T.cmd check
.\Run-M8T.cmd firmware
.\Run-M8T.cmd status
```

- `check` 显示版本、ART 编译状态、桌面组件、内存、热状态与动画。问号表示无法核实。
- `firmware` 核对两份性能配置的摘要及八条内核接口的可见性。不会修改内核或服务。
- **选择调整时**，先另存 `status` 显示的三个原值，再运行 `.\Run-M8T.cmd apply`。只关闭三项动画。已全关时跳过。执行期间不要拔线或手动改值。**需要恢复时**运行 `.\Run-M8T.cmd restore`，在升级前恢复。备份位于设备临时目录，可能被系统清理。遇到异常先看[恢复说明](adb/README.md)。
- macOS 或 Linux 可使用 `adb -d shell -T sh -s -- check < adb/m8t.sh`。其他操作替换 `check`。脚本限定机型、设备代号、固件、SDK、主用户与普通 ADB shell 身份。工作结束后可关闭 USB 调试。
- 有 Python 3.10+ 可运行 `python bench/frames.py --compare` 或 `python bench/frames.py --qq`，按提示手动操作。若平台工具仅解压在旁边，需追加 `--adb .\platform-tools\adb.exe`。查看[检测口径与工具路径](bench/README.md)。

### 效果与边界

单机对照中，移除 4×3 组件前后各从设置回桌面三次，700 毫秒内最慢帧的中位数从 **154.4 降到 41.1 毫秒**。数据仅针对这组桌面操作。QQ 启动时仍可能出现秒级停顿。未打包强制编译、降分辨率、锁频、禁用温控、后台限制、音乐数据清理或刷机操作。详见[实测与固件分析](docs/EVIDENCE.md)。

## English

**M8T Toolkit** is an independent, offline companion for the Shanling M8T running Android 13, firmware 1.76. Keep standard QQ Music. No root, firmware flashing or replacement player is required. Install the signed APK using the Android file manager or extract the ZIP on a trusted computer. Never submit either file to the system updater.

- [Release and checksums](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.0.0). Compare SHA-256 before installing. Revoke any temporary installation-source permission afterwards. The APK requests no Android permissions. It reads versions and animation values, stores optional local notes, and guides manual actions. Uninstallation removes those notes. It cannot restore changes made elsewhere.
- For quick returns, leave QQ on its home tab and press Home. Dismissing a task or clearing all can force-stop the player. Keeping services alive may cost battery. For slow Home returns, check all pages for Apple Music Recently Played. Optionally remove that large widget while keeping the small playback controls. Restore from the widget picker. Layout may change.
- Record the three scales before changing them in Developer options. To undo manual changes, set the three scales back individually. The companion cannot change global settings by itself.
- Optional [ADB tools](adb/README.md) require official [Platform-Tools](https://developer.android.com/tools/releases/platform-tools) and one authorized USB device. Use the commands above on Windows or feed `adb/m8t.sh` over stdin on macOS/Linux. The default is read-only. Only `apply` and `restore` change system settings. Back up the three values separately. The on-device backup can be lost from temporary storage. Restore before firmware upgrades and disable debugging when finished.
- One device showed shorter worst Home frames after widget removal. No claim is made about overall speed, audio quality or elimination of cold-start stalls. See [evidence and limitations](docs/EVIDENCE.md) and [manual frame tests](bench/README.md).

## 构建与测试 · Build and test

使用 Python 3.10+、JDK 17 或 21、Android SDK Platform 33、Build-Tools 34.0.0。在仓库根目录执行。Windows 脚本测试需要 Git for Windows 和 Windows PowerShell。构建不下载依赖。

Use Python 3.10+, JDK 17 or 21, Android SDK Platform 33 and Build-Tools 34.0.0. Set `ANDROID_HOME` or pass `--sdk`. Run from the source root. Windows script tests require Git for Windows and Windows PowerShell. Builds run offline.

```sh
python build.py
python -B -X utf8 adb/test_m8t.py
python -B -X utf8 bench/test_frames.py
python -B -X utf8 tests/test_windows.py
```

默认在 `dist/` 生成无签名 APK 并执行 Java 检查。自己的构建请使用自己的密钥。发布签名和系统固件签名相互独立。请勿上传密钥、设备备份、账号、音乐内容、原始日志和唯一标识符。

The default build runs Java checks and writes an unsigned APK to `dist/`. To sign your own build, set `M8T_KS_PASS` privately and run `python build.py --keystore /path/to/your.p12 --alias m8t`. Use a PKCS12 with equal store and key passwords outside the repository. A different signing key prevents in-place updates. To verify the release, use [apksigner](https://developer.android.com/tools/apksigner) with `verify --verbose --print-certs`.

**1.0.0 签名证书 SHA-256 / APK signer certificate SHA-256**

```text
2d503540325fd8aa30948b212b9652e414e6abce0cd4d043cb81b332ff239bd9
```

[MIT](LICENSE) · 与山灵、腾讯及 Apple 无隶属关系。反馈请只提供版本、步骤和匿名统计。Independent community project. Keep keys, backups, account data, raw logs, music files and unique identifiers out of issues and contributions.
