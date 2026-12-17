# M8T Toolkit

**Preview branch tools** · [Scroll timing](../bench/SCROLL.md#english) · [CPU clusters during scroll](../bench/PACING.md#english) · [App launch history](../bench/LAUNCH.md#english) · [Firmware and background CPU check](../adb/CHECK.md#english) · [Player idle CPU and freezing](../bench/IDLE.md#english) · [30-second thread check](../bench/THREADS.md#english) · [Download branch source](https://github.com/Chihvane/M8T-Toolkit/archive/refs/heads/preview/1.2.zip). Read recent first displays, sample background load or check whether a stopped player's processes actually freeze. These three checks work over USB without opening apps. The separate scroll check requires manually opening a list. These tools are included in the beta.2 desktop ZIP.

**Warm after playback?** From the extracted preview branch, run `python -B -X utf8 bench/multi.py` after [setup](../bench/THREADS.md#english). Only active main processes among eight supported players are sampled. This tool is available in the branch source.

[**Returning to a running app**](../bench/switch/README.md#english) compares a launcher intent, double Recents and task focus. The optional preview-branch USB script checks the target before switching. Its full call took about 1.41 seconds. Music app speedups have not been established.

[**Session Timers 0.1.0**](../session-timers/README.md#english) is a source-built Android library. In [paired periodic tests](../bench/timers/PULSE.md#english), one test worker used 0.027% of one core versus 1.884% with core timeout. P95 lateness bounds rose from 0.584 to 0.781 ms. Integration requires app source. No installed player was changed.

[**Scheduled workers on Android 13**](../bench/timers/QUEUE.md#english) compares the stock runtime and two isolated implementations. Includes worker retirement, delay and regression results. No system classes were replaced.

[**M8T Quick 0.2.0 · separate APK**](../quick/README.md#english) adds two or three numbered app buttons to one silent notification. With the shade open, 11/11 test taps reached Settings or M8T Toolkit on one V1.76 player. No music app speedup was measured. Test with Settings first. Players may resume audio.

[**M8T Frame Lab 0.2.0 · optional standalone APK**](../bench/cores/README.md#english) compares four CPU policies on a synthetic list. Restricting the test UI thread to big cores reduced median work time from 9.72 to 5.57 ms. Missed deadlines changed from 1/192 to 0/192 across four runs, then from 1/48 to 2/48 in a separate check. This single-device test affects only its own process.

> [!NOTE]
> [!WARNING]
> **Did you run `cache-early`?** Two frozen QQ Music playback processes were terminated in succession while playback was stopped. Use the [beta.2 desktop ZIP](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.2) and follow the [recovery guide](../adb/CACHE.md#english). Updating or removing the APK leaves the old setting in place. If you never used that command, no recovery is needed.

[Preview system guide](SYSTEM.md#english) · [Beta.2 APK, desktop ZIP and checksums](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.2.0-beta.2). On one M8T V1.76 we verified a beta.1 to beta.2 update, preservation of a test note, both language guides and removal of the test installation. The stable downloads below remain at 1.1.0. Measurements of widgets and animations do not quantify a firmware or beta.2 speedup.

[中文](../README.md) · [Release 1.1.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.1.0) · [Changelog](../CHANGELOG.md) · [Contributing](../CONTRIBUTING.md)

An independent, offline guide for stock firmware updates, reversible animation controls and performance checks on the Shanling M8T. No root required. The reference player runs Android 13, firmware 1.76.

> [!IMPORTANT]
> **Get system firmware only from [Shanling](https://en.shanling.com/download/123).** None of the GitHub assets can be flashed. Installing the APK updates only the companion app.

## Downloads

- [Signed APK](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/M8T-Toolkit-1.1.0.apk) · Install or update using the Android file manager. A top-right language switch selects Chinese or English. Revoke any temporary installation permission afterwards.
- [Desktop ZIP](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/M8T-Toolkit-1.1.0.zip) · Extract this archive on your computer. It includes the signed APK, source, scripts and tests. The automatic GitHub source archives contain source only.
- [SHA256SUMS](https://github.com/Chihvane/M8T-Toolkit/releases/download/v1.1.0/SHA256SUMS.txt) · Compare each download with its SHA-256. The APK signing certificate fingerprint for both releases is `2d503540325fd8aa30948b212b9652e414e6abce0cd4d043cb81b332ff239bd9`.

## Stock firmware guide

If firmware 1.76 or a newer build is installed, skip this update. Do not force a downgrade or reinstallation. Verify the exact model and check the [manufacturer’s download page](https://en.shanling.com/download/123) for eligible updates. The app has a fixed offline reference and cannot detect future releases.

1. Back up important data. If the ADB script saved animation values, restore them before a firmware change. If you used the preview's two-minute override, check its value and marker with `cache-check`, then use `cache-restore` on 1.76. The scripts reject unrecognized builds. Fully charge the player and keep at least 5 GB of internal space free after copying the file. These precautions combine the [Chinese](https://shanling.com/download/145) and [international](https://en.shanling.com/download/123) instructions.
2. For online updates use Wi-Fi and the player’s **Support → Update → Online Update**. Follow the stock prompts. Skip the remaining file steps.
3. For local updates copy the original Shanling ZIP, without unpacking it, to the root of internal storage. In the app, use **Update → Choose local ZIP**. Select the copy on the player. An optional [desktop checker](../firmware/README.md) works without USB debugging.
4. A match means that size and SHA-256 agree with the archived international sample. The project computed the digest. It does not establish device eligibility, validate a manufacturer signature or prove that other mirrors are identical. Stop on any mismatch or read failure.
5. For an eligible update, open **Support → Update → Local Update** on the player and select the verified stock file. Follow all prompts, maintain power and avoid interruptions. Recheck the installed version after restart. Contact Shanling if the updater rejects the file. No system downgrade or rescue procedure is provided.

## Measured results

| On one M8T running 1.76 throughout | Before | After | Time saved | Trials per condition |
| --- | ---: | ---: | ---: | ---: |
| Settings → Home, median of worst frames | 154.38 ms | 41.15 ms | 73.3% | 3 |
| Warm QQ return, mean final animation time | 405.78 ms | 297.74 ms | 26.6% | 5 |
| QQ → Home, mean final animation time | 511.71 ms | 112.67 ms | 78.0% | 5 |

The first test removed the Apple Music Recently Played widget while keeping the small playback controls. The other tests changed all three scales from 0.5× to off. These results apply to specific operations on one device. They do not measure firmware-to-firmware performance, overall speed, touch latency or audio quality. Long QQ cold-start pauses can remain. [Evidence](EVIDENCE.md) · [Anonymous data](measurements/evidence.csv)

## Tune and restore

- For quick returns keep standard QQ Music on its home tab and press Home. Swiping away the task or clearing all may force a cold start. Retained services may use battery.
- For slow Home returns, check every desktop page. Optionally remove only the large Recently Played list, usually 4×3. Keep the 4×1 controls. Use Remove and avoid Uninstall. Re-add from the widget picker to undo. Placement may change.
- Record the three original scales in Status, then adjust them manually under Developer options. To undo, set the three original values individually. Notes are local, separate from ADB backups and lost on uninstall.
- Optional [ADB commands and recovery](../adb/README.md) require trusted [Platform-Tools](https://developer.android.com/tools/releases/platform-tools) and a single authorized USB device. Use `Run-M8T.cmd check`, `firmware` or `status` for read-only diagnostics. Record your values independently. Only `apply` and `restore` write animation settings. The backup in device temporary storage may be lost. Disable debugging when finished.
- The preview includes read-only `art-check`, `cache-check` and optional `cache-exits` diagnostics. [Recovery](../adb/CACHE.md#english) is limited to a verified legacy change on the original device. `cache-early` is disabled.
- [Manual frame tests](../bench/README.md) use Python 3.10+ and ADB. Interactive prompts are in Chinese.

The APK declares no Android permissions. It reads app versions, system values and a user-selected local file. Official links open an external browser. No telemetry or firmware upload. On-device testing covered an in-place companion update and a real stock ZIP match. Animation writes and recovery were tested with mocks. Distribution is under [MIT](../LICENSE) for project code only. No affiliation with Shanling, Apple or Tencent.
