# 更新日志 · Changelog

助手版本与播放器的固件版本分别编号。The toolkit and device firmware have independent version numbers.

## [1.1.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.1.0)

### 新增 · Added

- 助手「固件」页增加山灵官网入口、版本提示、电量和空间读数、离线 SHA-256 文件核验。Official links, version guidance, battery and storage readings, and a local firmware checker.
- Windows PowerShell 与跨平台 Python 验包工具。Offline desktop checkers for the international V1.76 sample.
- [匿名实测数据与计算程序](docs/EVIDENCE.md)、中英文指南及反馈模板。Anonymized trials, reproducible metrics, bilingual guides and issue forms.

### 修正 · Fixed

- 允许明确空闲的副屏，继续拒绝焦点冲突。The benchmark tolerates inactive secondary displays while rejecting ambiguous focus.
- 统一从未舍入的数值计算展示比例。修正末次桌面测量的舍入表示，精确读数为 32.749789 ms。Reported percentages use unrounded measurements.

### 兼容性 · Compatibility

1.0.0 可直接升级，证书不变。没有新增 Android 权限。原厂系统没有改动。The companion supports in-place updates with the existing signer and no new permissions. No firmware is bundled or flashed.

[完整变更 / Compare](https://github.com/Chihvane/M8T-Toolkit/compare/v1.0.0...v1.1.0)

## [1.0.0](https://github.com/Chihvane/M8T-Toolkit/releases/tag/v1.0.0)

初版离线助手、可恢复动画脚本和桌面及 QQ 帧工具。Initial offline companion, reversible animation controls and frame diagnostics.
