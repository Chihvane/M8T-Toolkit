# 山灵 M8T V1.76 原厂包离线核对 / Offline firmware comparison

[中文](#中文) · [English](#english) · [返回工具包 / Toolkit](../README.md)

| 国际站参考包 / International reference | 数值 / Value |
| --- | --- |
| 参考文件名 / Example filename | `Shanling-M8T-V1.76.zip` |
| 字节 / Bytes | 1,269,452,465 |
| SHA-256 | `035008eab39666a3c26843aee2fa1dc339ec9df5d9246a89d6a6525f81f53df2` |

## 中文

**此摘要由本项目对从山灵国际站下载的 M8T V1.76 原厂 ZIP 实算，厂商未向本项目提供该校验值。** 匹配只说明文件长度和 SHA-256 与这份样本一致。工具不验证厂商签名、设备兼容性、升级条件或固件是否最新。

先把原始固件 ZIP 下载完成并存到本地磁盘，保持压缩包原样。只解压社区工具包，在工具包根目录运行下列任一方式。输入文件应为原厂固件。不要把工具包 ZIP 送入播放器升级程序。工具按块读取文件，不解压、不下载、不写固件、不连接播放器。无需 ADB、Root 或管理员权限。

- **Windows 无需 Python**　右键 `Verify-M8T.ps1`，选择「使用 PowerShell 运行」，在选择框打开固件 ZIP。也可在 PowerShell 中运行第一条命令，或用第二条指定文件。若本机策略阻止脚本，请改用 Python 或手动比对文件长度和 SHA-256。
- **Python 3.10+**　适用于 Windows、macOS 和 Linux，无第三方依赖。将示例路径改为实际的本地文件路径。

```powershell
.\Verify-M8T.ps1
.\Verify-M8T.ps1 ".\Shanling-M8T-V1.76.zip"
```

```sh
python -B firmware/verify.py "Shanling-M8T-V1.76.zip"
```

| 输出 / Output | 退出码 / Exit | 含义与操作 / Meaning |
| --- | --- | --- |
| `MATCH` | 0 | 字节数和摘要一致 / Both reference values agree |
| `MISMATCH` | 1 | 文件长度或摘要有差异，暂停使用并核对来源、地区和版本 / Size or hash differs. Check source, region and version before use |
| 其他 / Other | 2 | 输入不适用、取消或无法完整读取，未得出比对结论 / Invalid selection, cancellation or read failure. No conclusion |

## English

The project computed these values from a Shanling international M8T V1.76 firmware download. **The checksum is a community measurement.** Matching establishes agreement with this sample only. The tool does not authenticate a vendor signature, check hardware compatibility or determine update eligibility or the latest available version.

Save the complete, unmodified firmware ZIP on a local disk. Extract the community toolkit separately and run one of the commands above from its root directory. Pass the original firmware ZIP to the verifier. Keep the toolkit ZIP out of the system updater. Verification streams the file locally without extraction, downloads, flashing or device access. No ADB or administrative privileges are needed.

On Windows, right-click `Verify-M8T.ps1` and select **Run with PowerShell** to choose the ZIP, or provide the file path on the command line. If local policy blocks the script, use Python or compare the values manually. Python 3.10+ works on Windows, macOS and Linux using only the standard library. Use `python3` if required by your environment.

### 离线测试 / Offline tests

```sh
python -B firmware/test_verify.py
```

测试使用小型模拟文件，另核对两种工具的参考值是否一致。无需实际固件包。
Tests use synthetic files and check that both tools embed the same reference values. No firmware download is required.
