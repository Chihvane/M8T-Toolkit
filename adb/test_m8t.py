"""Offline tests. No ADB invocation, Android filesystem or real settings."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import unittest

HERE = Path(__file__).resolve().parent
SOURCE = (HERE / "m8t.sh").read_bytes()
SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe"
         if os.name == "nt" else Path(shutil.which("sh") or "/bin/sh"))
KEYS = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")
ORIGINAL = ("1.00", "0.5", "null")
FAKE_ID = "11223344aa55bb66"

# Match Android's settings, cmd and dumpsys output structure using synthetic data.
MOCK = r"""
id() { echo "$uid_fake"; }
cmd() {
    if [ "$*" = "activity get-current-user" ]; then echo "$user_fake"; return; fi
    [ "$1 $2 $3 $4" = 'package path --user 0' ] || return 1
    [ "$5" != com.aspiro.tidal ] || return 1
    echo 'package:/private/do-not-print/base.apk'
}
getprop() {
    case "$1" in
        ro.product.model) echo "$model_fake" ;;
        ro.product.device) echo "$device_fake" ;;
        ro.build.version.sdk) echo "$sdk_fake" ;;
        ro.build.display.id) echo "$fw_fake" ;;
        *) return 1 ;;
    esac
}
stat() {
    case "$2" in
        %u:%a) echo "$directory_fake" ;;
        %u:%a:%h) echo "$file_fake" ;;
        *) command stat "$@" ;;
    esac
}
settings() {
    case "$*" in
        '--user 0 get secure android_id') echo "$android_fake"; return 0 ;;
        'get global always_finish_activities')
            if [ "$policy_fake" = failed ]; then return 1; fi
            echo "$policy_fake"; return 0 ;;
        'get global cached_apps_freezer') echo "$freeze_fake"; return 0 ;;
        'list global')
            echo 'airplane_mode_on=0'
            echo 'private_key=do-not-print'
            if [ "$policy_literal" = yes ]; then echo 'always_finish_activities=null'; fi
            if [ "$literal_fake" = yes ]; then echo 'animator_duration_scale=null'; fi
            return 0 ;;
    esac
    [ "$2" = global ] || return 99
    case "$3" in
        window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
        *) return 98 ;;
    esac
    case "$1" in
        get)
            if [ -f "$3" ]; then
                IFS= read -r v < "$3"; printf '%s\n' "$v"
            else echo null; fi
            ;;
        put|delete)
            printf '%s\n' "$*" >> writes
            if [ "$3" = "$fail_key" ] && [ "$4" = "$fail_value" ]; then
                if [ "$fake_fault" = silent ]; then return 0; fi
                if [ "$fake_fault" = interrupt ]; then kill -TERM $$; fi
                return 3
            fi
            if [ "$1" = delete ]; then
                rm -f "$3"; echo 'Deleted 1 rows'
            else
                printf '%s\n' "$4" > "$3"
            fi
            ;;
        *) return 97 ;;
    esac
}
dumpsys() {
    case "$1 $2" in
        'power ')
            echo 'full=true'
            if [ "$power_fake" = yes ]; then
                echo 'Battery saver state machine:'
                echo '  Enabled=true'
                echo '    full=false'
                echo '    adaptive=true (advertise=true)'
            fi
            ;;
        'package com.spotify.music')
            echo '   versionName=9.0.1'
            echo '     path: /do-not-print/base.apk'
            echo '      arm64: [status=speed-profile] [reason=install-dm]'
            echo '      arm: [status=verify] [reason=install]'
            echo '     path: /do-not-print/split.apk'
            echo '      arm64: [status=speed-profile] [reason=install-dm]'
            echo '      arm: [status=do-not-print] [reason=do-not-print]'
            ;;
        'package com.tencent.qqmusic')
            echo '    versionName=21.0.7.3'
            echo '      arm64: [status=speed-profile] [reason=bg-dexopt]'
            echo '    private-log=do-not-print'
            ;;
        'package com.android.settings')
            echo '    versionName=13'
            echo '      arm64: [status=speed] [reason=cmdline]'
            ;;
        'package com.apple.android.music')
            echo '    versionName=7.0.3'
            echo '      arm64: [status=speed-profile] [reason=cmdline]'
            ;;
        'appwidget ')
            echo 'Providers:'
            echo '  provider=ProviderId{user:0, app:1, cmp:ComponentInfo{com.apple.android.music/com.apple.android.music.widget.RecentlyPlayedWidgetProvider}}'
            echo 'Widgets:'
            if [ "$widgets_fake" = empty ]; then echo 'Hosts:'; return 0; fi
            for host in com.android.launcher3 other.home; do
                for type in AppleMusicWidget RecentlyPlayedWidgetProvider; do
                    echo "  host=HostId{user:0, app:1, hostId:1024, pkg:$host}"
                    echo "  provider=ProviderId{user:0, app:1, cmp:ComponentInfo{com.apple.android.music/com.apple.android.music.widget.$type}}"
                done
            done
            if [ "$widgets_fake" != truncated ]; then echo 'Hosts:'; fi
            ;;
        'thermalservice ') echo 'Thermal Status: 0' ;;
    esac
}
"""


class Script(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory(dir=HERE)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.backup = self.root / "state/original"
        self.log = self.root / "writes"
        self.set_values(ORIGINAL)
        self.assertNotIn(b"\r", SOURCE)
        src = SOURCE.decode("utf-8")
        for old, new in (
            ("PATH=/system/bin:/system/xbin", "PATH=/usr/bin:/bin"),
            ("dir=/data/local/tmp/m8t-animations-v1", "dir=./state"),
            ("/proc/meminfo", "./meminfo"),
            ("/proc/pressure/", "./pressure/"),
            ("/sys/devices/system/cpu/cpufreq/", "./cpu/"),
            ("/dev/cpuset/", "./cpuset/"),
            ('main "$@" </dev/null 2>/dev/null', MOCK + '\nmain "$@" </dev/null'),
        ):
            self.assertEqual(src.count(old), 2 if old == "/dev/cpuset/" else 1, old)
            src = src.replace(old, new)
        self.assertNotIn("/data/local/tmp/", "\n".join(
            line for line in src.splitlines() if not line.startswith("#")))
        self.source = src
        (self.root / "meminfo").write_bytes(b"MemAvailable:  1048576 kB\n")

    def set_values(self, values):
        for key, value in zip(KEYS, values):
            path = self.root / key
            if value == "null":
                path.unlink(missing_ok=True)
            else:
                path.write_bytes((value + "\n").encode("ascii"))

    def values(self):
        return tuple(p.read_text().strip() if p.is_file() else "null"
                     for p in (self.root / key for key in KEYS))

    def run_script(self, *args, ok=True, **overrides):
        env = dict(os.environ)
        env.pop("BASH_ENV", None)
        env.pop("ENV", None)
        env.update(model_fake="Shanling M8T", device_fake="Shanling_M8T", uid_fake="2000",
                   sdk_fake="33", fw_fake="1.76", user_fake="0", android_fake=FAKE_ID,
                   directory_fake="2000:700", file_fake="2000:600:1", literal_fake="no",
                   fail_value="0.0", fail_key="", fake_fault="", widgets_fake="full",
                   policy_fake="null", freeze_fake="null", policy_literal="no", power_fake="yes")
        env.update(overrides)
        res = subprocess.run([str(SHELL), "-s", "--", *args], input=self.source.encode("utf-8"),
                             cwd=self.root, env=env, capture_output=True, timeout=15)
        output = (res.stdout + res.stderr).decode("utf-8", errors="replace")
        self.assertEqual(res.returncode, 0 if ok else 1, (args, output))
        self.assertNotIn(FAKE_ID, output)
        self.assertNotIn("do-not-print", output)
        return output

    def test_firmware(self):
        self.source = (self.source.replace("/vendor/etc/perf/", "./")
                       .replace("/sys/", "./sys/").replace("/proc/", "./proc/"))
        (self.root / "commonresourceconfigs.xml").write_bytes(b"fixture")
        result = self.run_script("firmware")
        self.assertIn("commonresourceconfigs.xml  DIFFERENT", result)
        self.assertIn("targetresourceconfigs.xml  UNKNOWN", result)
        self.assertEqual(result.count("NOT_VISIBLE"), 8)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.backup.parent.exists())
        self.run_script("firmware", ok=False, fw_fake="1.75")

    def test_read_only(self):
        summary = self.run_script()
        for text in ("21.0.7.3", "speed-profile", "reason=bg-dexopt", "7.0.3",
                     "ART(arm64)=speed ", "4×3)=1", "4×1)=1", "1024 MiB", "Thermal Status  0"):
            self.assertIn(text, summary)
        self.run_script("status")
        self.run_script("restore", ok=False)
        self.assertFalse(self.backup.parent.exists())
        self.assertFalse(self.log.exists())

    def test_app_aggregate(self):
        summary = self.run_script("check")
        self.assertNotIn("TIDAL", summary)
        self.assertEqual(summary.count("  version="), 13)
        for text in ("Spotify  version=9.0.1", "ART(arm64)=speed-profile reason=install-dm x2",
                     "ART(arm)=verify reason=install x1", "ART(arm)=? reason=? x1",
                     "Launcher3  version=?  ART=?", "Google WebView", "DocumentsUI"):
            self.assertIn(text, summary)
        self.assertFalse(self.log.exists())

    def test_system_readings(self):
        for name, value in {
            "meminfo": "MemAvailable: 1024 kB\nSwapFree: 0 kB\nSwapTotal: 3145728 kB",
            "pressure/cpu": "some avg10=2.31 avg60=1.21 total=109",
            "pressure/memory": "some avg10=0.00 avg60=0.11 total=1",
            "pressure/io": "some avg10=101.42",
            "cpuset/top-app/cpus": "0-7", "cpuset/foreground/cpus": "0-3,6",
            "cpu/policy0/scaling_governor": "walt", "cpu/policy0/scaling_min_freq": "614400",
            "cpu/policy0/scaling_cur_freq": "1804800", "cpu/policy4/scaling_governor": "do-not-print",
        }.items():
            dest = self.root / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes((value + "\n").encode("ascii"))
        summary = self.run_script("check", policy_fake="1", freeze_fake="disabled")
        for text in ("always_finish_activities=1", "cached_apps_freezer=disabled",
                     "full=false  adaptive=true", "governor=walt", "614400 / 1804800 / ?",
                     "policy4  governor=?", "top-app=0-7  foreground=0-3,6",
                     "CPU=2.31  memory=0.00  IO=?", "SwapFree/Total  0 / 3072 MiB"):
            self.assertIn(text, summary)
        self.assertFalse(self.log.exists())

    def test_unknown_policy(self):
        summary = self.run_script("check", power_fake="no")
        self.assertIn("always_finish_activities=unset  cached_apps_freezer=unset", summary)
        self.assertIn("full=?  adaptive=?", summary)
        for env in (dict(policy_fake="failed"), dict(policy_fake="do-not-print"), dict(policy_literal="yes")):
            self.assertIn("always_finish_activities=?", self.run_script("check", **env))
        self.assertFalse(self.log.exists())

    def test_widget_section_boundaries(self):
        for section, expected in (("empty", "0"), ("truncated", "?")):
            summary = self.run_script("check", widgets_fake=section)
            self.assertIn("4×3)=" + expected, summary)
            self.assertIn("4×1)=" + expected, summary)
        self.assertFalse(self.log.exists())

    def test_apply_repeat_restore(self):
        self.run_script("apply")
        self.assertEqual(self.values(), ("0.0",) * 3)
        old = self.backup.read_bytes()
        self.assertNotIn(FAKE_ID.encode(), old)
        self.run_script("apply")
        self.assertEqual(self.backup.read_bytes(), old)
        self.assertEqual(len(self.log.read_text().splitlines()), 3)
        self.assertIn("1.00 / 0.5 / null", self.run_script("status"))
        self.run_script("restore")
        self.assertEqual(self.values(), ORIGINAL)
        self.assertFalse(self.backup.exists())
        self.assertFalse((self.root / "state/lock").exists())

    def test_already_zero(self):
        self.set_values(("0", "0.0", "0.00"))
        self.run_script("apply")
        self.assertFalse(self.backup.parent.exists())
        self.assertFalse(self.log.exists())

    def test_wrong_context(self):
        for env in (dict(sdk_fake="34"), dict(user_fake="10"), dict(model_fake="M8T"),
                    dict(fw_fake="1.77"), dict(uid_fake="0"), dict(device_fake="other"),
                    dict(android_fake="null"), dict(literal_fake="yes")):
            with self.subTest(env=env):
                self.run_script("apply", ok=False, **env)
        self.run_script("apply", "extra", ok=False)
        self.run_script("apply; touch PWN", ok=False)
        self.assertFalse((self.root / "PWN").exists())
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.log.exists())

    def test_unsafe_values(self):
        self.set_values(("$(touch PWN)", "0", "10.0"))
        self.run_script("apply", ok=False)
        self.assertFalse((self.root / "PWN").exists())
        self.assertFalse(self.log.exists())

    def test_corruption_and_other_device(self):
        self.run_script("apply")
        old = self.backup.read_bytes()
        self.run_script("restore", ok=False, android_fake="0011223344556677")
        self.run_script("restore", ok=False, directory_fake="0:777")
        self.run_script("restore", ok=False, file_fake="2000:600:2")
        for bad in (old + b"\n", old.replace(b"0.5", b"0.7"), b"$(touch PWN)\n0\n0\n0\n"):
            self.backup.write_bytes(bad)
            self.run_script("restore", ok=False)
            self.run_script("apply", ok=False)
        self.assertFalse((self.root / "PWN").exists())
        self.assertEqual(len(self.log.read_text().splitlines()), 3)
        self.assertEqual(self.values(), ("0.0",) * 3)

    def test_failures_and_interrupt(self):
        for fault in ("error", "silent", "interrupt"):
            with self.subTest(fault=fault):
                out = self.run_script("apply", ok=False, fail_key=KEYS[1], fake_fault=fault)
                # TERM can fire while the mock settings command has stdout
                # redirected. Always assert durable state, even without a banner.
                if fault != "interrupt":
                    self.assertIn("Rolled back", out)
                self.assertEqual(self.values(), ORIGINAL)
                self.assertFalse(self.backup.exists())
                self.assertFalse((self.root / "state/lock").exists())

    def test_interrupted_restore(self):
        self.run_script("apply")
        self.run_script("restore", ok=False, fail_key=KEYS[1], fail_value="0.5")
        self.assertTrue(self.backup.exists())
        self.assertEqual(self.values(), ("1.00", "0.0", "0.0"))
        self.run_script("apply", ok=False)
        self.run_script("restore")
        self.assertEqual(self.values(), ORIGINAL)

    def test_manual_change(self):
        self.run_script("apply")
        self.set_values(("0.0", "2.0", "0.0"))
        self.run_script("apply", ok=False)
        self.run_script("restore", ok=False)
        self.assertTrue(self.backup.exists())
        self.assertEqual(self.values(), ("0.0", "2.0", "0.0"))

    def test_existing_lock(self):
        (self.root / "state/lock").mkdir(parents=True)
        self.run_script("apply", ok=False)
        self.assertFalse(self.log.exists())
        self.assertTrue((self.root / "state/lock").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
