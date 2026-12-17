# 参与项目 · Contributing

[项目首页](README.md) · [提交问题 / Issues](https://github.com/Chihvane/M8T-Toolkit/issues/new/choose)

欢迎提供可复现的问题、匿名测量或改进补丁。请标明型号、系统版本、应用版本、触发步骤、每组次数及恢复情况。请勿附带音乐、账号、原始日志、序列号、Android ID、设备备份、固件包或任何密钥。

Report the exact model, OS, app version, steps, sample counts and recovery status. Share only anonymized measurements. Do not include music, account details, raw logs, serial numbers, Android IDs, device backups, firmware or keys.

## 构建 · Build

[Frame Lab 独立构建与实测](bench/cores/README.md) · [Build the standalone Frame Lab](bench/cores/README.md#english).

要求 Python 3.10+、JDK 17 或 21、Android SDK Platform 33 和 Build-Tools 34.0.0。设置 `ANDROID_HOME`，或向 `build.py` 传入 `--sdk`。使用 JDK 21 验证了发布版。构建脚本离线运行，生成未签名 APK，执行 Java 断言并检查清单、入口和对齐。

Use Python 3.10+, JDK 17 or 21, Android SDK Platform 33 and Build-Tools 34.0.0. Set `ANDROID_HOME` or pass `--sdk`. Releases were tested on JDK 21. The offline build outputs an unsigned APK under `dist/` and runs checks for Java logic, manifest, entry point and alignment.

```sh
python build.py
python -B -X utf8 firmware/test_verify.py
python -B -X utf8 bench/test_frames.py
python -B -X utf8 bench/test_system.py
python -B -X utf8 bench/test_present.py
python -B -X utf8 docs/measurements/scroll_check.py
python -B -X utf8 bench/test_launch_history.py
python -B -X utf8 bench/test_player_idle.py
python -B -X utf8 bench/timers/verify.py
python -B -X utf8 bench/cores/verify.py
python -B -X utf8 bench/test_cores.py
python -B -X utf8 adb/test_m8t.py
python -B -X utf8 adb/test_art.py
python -B -X utf8 adb/test_cache.py
python -B -X utf8 adb/test_check.py
python -B -X utf8 tests/test_windows.py
python -B -X utf8 docs/measurements/verify.py --lang both
python -B -X utf8 docs/measurements/system.py
python -B -X utf8 docs/measurements/idle_plot.py
```

Windows 脚本测试需要 Git for Windows 和 Windows PowerShell。自己的签名密钥应放在项目目录外。不要在代码、命令历史或公开构建日志里写密码。

For your own builds, keep your PKCS12 signing key outside the repository. Supply its password privately via `M8T_KS_PASS` and run `python build.py --keystore /path/to/key.p12 --alias m8t`. Use the same key and store password. A different signer prevents an in-place update over the community APK. Never share signing material.

## 提交前 · Before submitting

- 保持默认检查只读。涉及设置写入时，包含机型限制、异常处理、恢复路径和模拟回归测试。Keep diagnostics read-only by default. Include device gates, failure handling, restoration and mock tests for writes.
- 区分固件版本、应用版本和布局变化。每次只比较一个变量，记录测试局限。Separate firmware, application and layout changes. State what each metric measures.
- 仅提交你有权按 MIT 许可分发的代码与匿名数据。Only contribute code and anonymous data you can distribute under MIT.
- 若发现安全问题，请避免在公开报告中披露敏感细节。Do not disclose sensitive details in public bug reports.
