# M8T 快切 · M8T Quick

[下载 0.2.0 预览 APK](https://github.com/Chihvane/M8T-Toolkit/releases/download/quick-v0.2.0/M8T-Quick-0.2.0.apk) · [SHA-256](https://github.com/Chihvane/M8T-Toolkit/releases/download/quick-v0.2.0/SHA256SUMS.txt) · [上一版](https://github.com/Chihvane/M8T-Toolkit/releases/tag/quick-v0.1.0) · [返回助手](../README.md) · [English](#english)

**从正在使用的应用切到另一个应用，省去返回桌面和翻页找图标的步骤。** 适用于山灵 M8T、Android 13。无需 Root 或电脑。不会更换默认桌面，不清理最近任务。保留原桌面和播放小组件。

![通知内的三个独立按钮示意图](buttons.svg)

*三按钮示意，实际宽度由系统决定。只在 QQ 音乐和 Apple Music 之间切换，选两个按钮即可。*

| 用法 | 点按通知后的动作 |
| --- | --- |
| **多应用直达** | 按勾选顺序显示 2 或 3 个带编号的按钮。点名称直接进入目标。要调整选择，请重新打开快切图标 |
| **显示应用列表入口** | 打开常用和其他应用。默认优先显示最多四个音乐入口，可长按图标调整，最多固定八个 |
| **显示直达入口** | 打开你选定的应用。若要回到列表，可从原图标进入 |
| **不开通知** | 从图标直接使用应用列表，保留固定顺序 |

> [!IMPORTANT]
> 音乐软件可能在打开时自动续播。首次试用建议先选「设置」和「时钟」。只有你主动选了目标、确认包名并启用直达，点通知才会打开该目标。快切不发播放键。

## 在播放器上使用

1. 在发行页核对 APK 和 SHA-256。用文件管理器安装后打开 **M8T 快切**。若临时允许该来源安装，完成后按原设置恢复。
2. 点 **通知栏 → 多应用直达 · 选 2–3 个**。按需允许[发送通知](https://developer.android.com/develop/ui/views/notifications/notification-permission)。按想要的顺序勾选不同应用，点「下一步」，核对名称、编号和包名，再点 **显示这组入口**。下拉通知栏，点带编号的按钮。长名称可能缩短，相近名称请按编号区分。
3. 只想用列表时，选「显示应用列表入口」。解锁后下拉通知栏，点 **M8T 应用**。
4. 经常切回同一应用时，长按它的图标，点「设为直达」，核对包名后确认。在「通知栏」选择「显示直达入口」。这时再点 **M8T 直达** 会打开所选应用。一次只显示一条静音通知。变更目标后需要重新启用直达。
5. 系统重启、强行停止、关闭通知等操作可能让入口消失。需要时重新开启。若看不到入口，先检查系统设置中快切的通知权限和通知类别。若文字过长，试用两按钮模式。

重新选择一组应用会替换原快切通知。关闭快切通知会清掉多应用选择，保留单应用直达选择和常用列表。

要撤销时，从图标打开快切，在「通知栏」中关闭快切通知、清除直达目标。可在系统设置中撤销通知权限，或卸载快切来移除本地配置。回装 0.1.0 可能需要先卸载并重新选择常用应用。无需重置默认桌面、USB 调试或缓存冻结策略。

## 为什么从通知栏进入

在一台 M8T V1.76 的安卓模式下，Android 接受了临时 HOME 角色并解析到第三方桌面，但按 Home 时又指定原厂 Launcher3。第三方磁贴也有类似限制。系统显示添加对话框，确认后仍只有原来的八个开关。实测和[固件分析](../docs/SYSTEM.md#home-and-tiles)都支持保留原有入口。快切没有注册桌面或磁贴服务。

## 在 M8T 上的结果

### 0.2.0 · 多应用直达

在一台 M8T V1.76 上下拉通知栏，分别点按系统设置和 M8T 流畅助手。双按钮 5/5、三按钮 6/6 进入预期前台。11 次均只点一个按钮，未观察到桌面或快切列表恢复。点击命令开始至目标恢复回调的中位数为 230 ms。移除助手后点失效入口，快切返回列表并清掉该组通知。没有测音乐应用首帧、播放连续性或整机提速。

| 布局 | 点按位置 | 目标前台 | 点击命令至恢复回调中位数 |
| --- | --- | ---: | ---: |
| 两个按钮 | 1 流畅助手、2 设置 | 5/5 | 248 ms |
| 三个按钮 | 1 设置、3 流畅助手 | 6/6 | 221 ms |

[11 条匿名记录](rows.csv)均从系统下拉通知栏后直接点击。列表方式需要点列表入口，再点目标图标。多应用模式省去中间列表。旧版单应用直达本来就只需一次点按。

- 实验条件为 Android 13、原厂桌面、三项动画关闭、1080 × 2160、480 dpi。两组首次点按均从快切出发，随后在两个目标间交替。三按钮中的时钟只检查显示和顺序。
- 时间范围为 174–356 ms。使用设备时间与 `wm_on_resume_called`，包含输入命令开销，未计下拉时间。两按钮组含一次助手进程启动。样本组不对等，不能将两组中位数相减当成提速。
- 另一次测试从 0.1.0 覆盖升级至 0.2.0，常用项和原单应用选择保留，单应用和列表入口各复测一次。早期调试遇到脚本坐标上限、安装前置条件和窗口识别问题，其中有两次多应用按钮点击。修正脚本后从头跑完正式组，调试数据未计入。

### 0.1.0 · 列表与单应用入口

V1.76、Android 13、三项动画关闭。测试程序只向此次临时安装的快切授予通知权限。通知栏已展开，核对标题、正文和所属包后，用 Android 输入命令点击标题。一次从桌面进入列表，两次从系统设置进入列表。直达三次均从快切打开已运行的系统设置。

| 入口 | 前台焦点命中 | 发出点击命令至目标恢复 | 来源暂停至目标恢复 |
| --- | ---: | ---: | ---: |
| M8T 应用 | 3/3 | 128 ms | 28 ms |
| M8T 直达 | 3/3 | 190 ms | 73 ms |

时间为每组中位数。[六条匿名记录](measurements.csv)以点击命令前的设备时间为零点，`command_ms` 为命令自身用时。后两列分别取目标的 `wm_on_resume_called` 和同轮该事件与来源 `wm_pause_activity` 之差。没有减去命令开销，未计入下拉手势。六个观察窗中均未见桌面恢复事件。关闭通知和清除直达目标后分别核对了通知消失。

两行的起点和目标不同，不能用它们计算提速比例。没有测量首帧上屏或内容可操作时间，没有拿音乐应用做直达测试，也没有与手动操作计时比较。

## 隐私与限制

- 唯一申请的权限是发送通知。列表功能可离线使用，无需授权。没有网络请求、开机启动、轮询、无障碍服务、悬浮窗或保活服务。快切无法读取别的通知。
- 只查询当前用户可见的启动入口。列表在内存中处理，固定顺序与直达选择保存在应用私有偏好中。列表和单应用通知使用通用文字。多应用通知会显示所选应用名称和编号。所有模式均要求系统不在锁屏显示。已获系统授权的通知读取工具可能访问通知和点击操作。
- 直达通过私有活动复核屏幕状态、入口、UID 和首次安装时间。检测到入口失效时回到列表。重装、停用或更换启动组件后可能需要重新选择。程序只发送普通启动请求，恢复页面和冷启动行为取决于目标应用及系统。
- 此功能减少往返桌面的步骤，不能消除应用的内存回收、停播 CPU 占用或固件的调度问题。没有修改 CPU、温控、桌面、音频参数或编译模式。请勿把 APK 交给固件升级程序。

## 从源码构建

在项目根目录使用 Python 3.10+、JDK 17 或 21、Android SDK Platform 33、Build Tools 34.0.0。

```sh
python -B -X utf8 quick/build.py --sdk "/path/to/Android/Sdk"
python -B -X utf8 quick/verify.py
```

构建运行 Java 排序、标签、选择数量和失效令牌测试，检查组件与权限，输出未签名的 `quick/dist/M8T-Quick-0.2.0-unsigned.apk`。自行签名参照[贡献指南](../CONTRIBUTING.md)。使用自己的证书无法覆盖社区签名的同名 APK。

## English

M8T Quick offers a shortcut from the notification shade while preserving the stock home screen, widgets and recent tasks. It is a separate APK for the Shanling M8T running Android 13. No root, ADB or firmware update is required.

1. Verify the release APK and install it. Open M8T Quick. Test with **Settings** first. Music players may resume audio on launch.
2. In **Shortcuts → Choose 2–3 apps**, allow notifications and select apps in the order you want. Tap **Next**, verify the names, numbers and package IDs, then tap **Show shortcuts**. This mode shows app names to anyone viewing the unlocked notification and potentially to authorized notification listeners. Check slot numbers if labels look similar.
3. For the grid, open **Shortcuts** and select **Show app list shortcut**. Allow notifications if desired. Unlock, pull down and tap **M8T apps**. The grid also works without notifications.
4. To switch to one app, hold its icon, choose **Set as direct target** and confirm its package. In Shortcuts, choose **Show direct shortcut**. The single silent notification now reads **M8T direct**. Changing targets requires enabling the direct shortcut again.
5. If the shortcut disappears after a reboot or force stop, re-enable it. To remove it, open Shortcuts from the app icon, hide the notification and clear the direct target. Revoke notification permission in Settings or uninstall to remove local preferences.

Hiding the notification clears the multi-app selection. Favorites and the single direct selection remain separate. The only requested permission is to post notifications. The app cannot read other notifications. It uses visible launcher entries in memory and stores favorites and the direct selection locally. An internal activity checks lock state, component, UID and first install time. Re-select replaced or invalid targets. A notification listener with access may be able to invoke an action. No boot service, overlay, network access or polling. App startup and audio behavior remain under the target app’s control.

On one M8T V1.76 with the shade open, 5/5 taps in the two-button layout and 6/6 in the three-button layout reached Settings or M8T Toolkit. Median time from the start of the tap command to the target resume callback was 230 ms. Neither Home nor the grid resumed in these windows. Tapping a removed target returned to the grid and cleared the group. These checks do not measure music app performance, playback continuity or first-frame time.

The [11 samples](rows.csv) include one Toolkit process launch in the two-button group. Clock was shown but never launched. The two groups have different starting conditions and do not support a speed comparison. We excluded setup attempts, including two taps before correcting a window-name check. A separate upgrade check preserved favorites and the original direct target.

In 0.1.0 on one V1.76 device with animations disabled, the grid and the direct route each reached the expected foreground in all three attempts. Median time from the shell tap command to the target resume callback was 128 ms for the grid and 190 ms for already-running Android Settings. The corresponding pause-to-resume intervals were 28 and 73 ms. The shade was already open. No Home resume event was seen in the six windows. These different routes are functional checks. The [samples](measurements.csv) do not measure presentation, total gesture time, music player performance or speedup.

The offline build above requires Python 3.10+, JDK 17 or 21, Android SDK Platform 33 and Build Tools 34.0.0. It checks the manifest and runs ordering and shortcut policy tests before producing an unsigned APK. The [MIT license](../LICENSE) covers the project’s original code.
