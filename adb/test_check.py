"""Test the Android script with synthetic /proc snapshots and log events. No ADB."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("sh") or "/bin/sh"))
SOURCE = Path(__file__).with_name("m8t-check.sh")
FAKE = r"""
id() { echo "$who"; }
cmd() { echo "$usr"; }
getconf() { echo "$hz"; }
getprop() {
    case "$1" in
    ro.product.model) echo 'Shanling M8T';;
    ro.product.device) echo Shanling_M8T;;
    ro.build.version.sdk) echo 33;;
    ro.build.display.id) echo "$fw";;
    esac
}
cat() { echo "$chip"; }
uname() { echo 5.15.137-test; }
sha256sum() { echo "abc secret"; }
dumpsys() { printf '%s\n' "$cache_state"; echo secret; }
device_config() { echo "unexpected device_config call" >&2; return 1; }
pidof() { echo "$service"; }
logcat() {
    echo "100.001 777 13 E ANDR-PERF-RESOURCEQS: secret Failed to apply optimization here [6, 0]"
    echo "100.002 777 13 E ANDR-PERF-OPTSHANDLER: secret Failed to read /sys/module/lpm_levels/parameters/bias_hyst"
    echo "100.003 777 13 E ANDR-PERF-RESOURCEQS: secret Failed to apply optimization [2,1]"
    echo "100.004 555 13 E ANDR-PERF-RESOURCEQS: secret Failed to apply optimization here [6, 0]"
    echo "100.005 777 13 E other: secret Failed to apply optimization [2,0]"
}
sleep() { cd ../two || exit 7; }
ps() {
    echo '100 system_server'
    echo '101 com.tencent.qqmusic:Service'
    echo '102 com.tencent.qqmusic'
    echo '103 secret'
    echo '104 com.tencent.qqmusic.evil'
}
cd one || exit 7
"""


class TestCheck(unittest.TestCase):
    def run_fake(self, *, expected=0, span=12, **options):
        env = dict(os.environ, who="2000", usr="0", hz="100", fw="1.76", chip="394", service="777")
        env["cache_state"] = "use_freezer=true\nfreeze_debounce_timeout=120000"
        for k in ("ENV", "BASH_ENV"):
            env.pop(k, None)
        env.update(options)
        code = SOURCE.read_bytes()
        self.assertNotIn(b"\r", code)
        shell = code.decode().replace("/proc/", "./proc/").replace("/sys/", "./sys/")
        shell = shell.replace("PATH=/system/bin", "PATH=/usr/bin:/bin\n"+FAKE)
        with tempfile.TemporaryDirectory(dir=SOURCE.parent) as tmp:
            for j, name in enumerate(("one", "two")):
                data = Path(tmp, name, "proc")
                (data / "pressure").mkdir(parents=True)
                (data / "uptime").write_text(f"{100+j*span} 0\n")
                (data / "pressure/cpu").write_text(f"some avg10=0.0 total={1200000*j}\n")
                for pid in range(100, 105):
                    folder = data / str(pid)
                    folder.mkdir()
                    # 101 is a restarted PID. A task name may itself contain ')'.
                    start = 900 + (j if pid == 101 else 0)
                    stat = [str(pid), "(secret ) stat)", "S"] + ["0"]*10 + [str(j*600), "30"] + ["0"]*6 + [str(start)]
                    (folder/"stat").write_text(" ".join(stat)+"\n")
            r = subprocess.run([str(SHELL), "-s"], input=shell.encode(), env=env, cwd=tmp,
                               timeout=30, capture_output=True)
        out = (r.stdout + r.stderr).decode()
        self.assertEqual(expected, r.returncode, out)
        self.assertNotIn("secret", out)
        self.assertNotIn("evil", out)
        self.assertNotIn("unexpected device_config call", out)
        return out

    def test_counts_and_redaction(self):
        out = self.run_fake()
        self.assertIn("performance_events 3 ddr_apply_fail 1", out)
        self.assertIn("bias_read_fail 1 cpu_apply_fail 1", out)
        self.assertIn("freezer true timeout_ms 120000", out)
        self.assertIn("power_binary different", out)
        self.assertIn("sample complete", out)

    def test_two_minute_delay_requires_separate_ownership_check(self):
        for flag in ("true", "false"):
            out = self.run_fake(cache_state=f"  use_freezer={flag}\n  freeze_debounce_timeout=120000")
            self.assertIn(f"freezer {flag} timeout_ms 120000", out)
            self.assertIn("value alone cannot identify its source", out)
            self.assertIn("cache-check to verify the toolkit marker and override", out)
            self.assertIn("No changes made", out)
            self.assertNotIn("cache-restore", out)

    def test_other_or_ambiguous_delay_is_not_the_retired_preset(self):
        for value in ("600000", "90000", "1200000", "unknown", "120000\nfreeze_debounce_timeout=600000"):
            out = self.run_fake(cache_state="use_freezer=true\nfreeze_debounce_timeout=" + value)
            self.assertNotIn("WARNING 120000", out)
            if value.isdigit():
                self.assertIn("freezer true timeout_ms " + value, out)
            else:
                self.assertIn("freezer unknown", out)

    def test_identity_and_labels(self):
        for key, value in dict(who="0", usr="10", chip="467", hz="250", fw="1.77").items():
            with self.subTest(key=key):
                out = self.run_fake(expected=2, **{key: value})
                self.assertEqual(out.strip(), "STOP unsupported device, firmware or shell")

    def test_stable_process_only(self):
        out = self.run_fake()
        self.assertIn("one_core_pct qqmusic 50.00 processes 1", out)
        self.assertIn("unpaired_observations 2", out)
        self.assertEqual(out.count("one_core_pct"), 2)
        self.assertIn("pressure_some_pct cpu 10.00", out)
        self.assertIn("pressure_some_pct memory unknown", out)

    def test_unknown_is_not_zero(self):
        out = self.run_fake(service="777 778")
        self.assertIn("performance_events unknown", out)
        self.assertNotIn("ddr_apply_fail", out)
        self.assertIn("sample invalid", self.run_fake(expected=3, span=24))


if __name__ == "__main__":
    unittest.main()
