"""Offline fixtures for return.sh. Never starts adb or an Android application."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest

SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("sh") or "/bin/sh"))
SCRIPT = Path(__file__).with_name("return.sh")
FAKE = r"""
exec 3>&2
id() { echo 2000; }
getprop() {
    case "$1" in
      ro.product.model) echo 'Shanling M8T' ;;
      ro.product.device) echo Shanling_M8T ;;
      ro.build.version.sdk) echo 33 ;;
      ro.build.display.id) echo "$FW" ;;
    esac
}
pidof() { echo "$LIVE"; }
sleep() { :; }
am() {
    echo "REQUEST $*" >&3
    [ "$*" = 'task focus 64' ] && [ "$FAIL" != 1 ] || return 1
    if [ "$FAIL" != 2 ]; then visibility=true; fi
}
cmd() {
    case "$*" in
      'activity get-current-user') echo "$OWNER" ;;
      'package resolve-activity --user 0 --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER com.android.settings')
          echo "$ICON" ;;
      'activity stack list')
          printf ' taskId=64: %s bounds=[0,0][1080,2160] userId=0 visible=%s topActivity=ComponentInfo{%s}\n' "$FULL" "$visibility" "$TOP"
          [ "$BROKEN" != stack ] ;;
      *) return 1 ;;
    esac
}
dumpsys() {
    case "$*" in
      'window policy')
          printf ' showing=%s\n inputRestricted=%s\n screenState=%s\n' "$LOCK" "$LOCK" "$POWER"
          [ "$BROKEN" != policy ] ;;
      'activity activities')
          echo "$ACTIVITIES"
          [ "$BROKEN" != activity ] ;;
      *) return 1 ;;
    esac
}
visibility=false
"""
DATA = """  * Task{ab #64 type=standard A=1000:com.android.settings.root U=0 visible=false visibleRequested=false mode=fullscreen translucent=true sz=1}
    * Hist #0: ActivityRecord{abc u0 com.android.settings/.Settings} t64}
      app=ProcessRecord{dec 456:com.android.settings/1000}
      mActivityComponent=com.android.settings/.homepage.SettingsHomepageActivity
      state=STOPPED stopped=true delayedResume=false finishing=false
      mAppStopped=true"""
PKG = "com.android.settings"
ACT = PKG + "/" + PKG + ".Settings"
GO = "return-audio-ready"


class TestReturn(unittest.TestCase):
    def invoke(self, *args, requests=0, ok=False, **params):
        source = SCRIPT.read_text(encoding="utf8").replace("PATH=/system/bin", "PATH=/usr/bin:/bin")
        env = dict(os.environ)
        for k in ("ENV", "BASH_ENV"):
            env.pop(k, None)
        env.update(dict(FW="1.76", OWNER="0", ICON=PKG + "/.Settings", LIVE="456", LOCK="false",
                        POWER="SCREEN_STATE_ON", BROKEN="", ACTIVITIES=DATA, FULL=ACT, TOP=ACT, FAIL=""))
        env.update(params)
        p = subprocess.run([str(SHELL), "-s", "--", *args], input=(FAKE+source).encode("ascii"),
                           capture_output=True, env=env, timeout=10)
        self.assertEqual((p.returncode, p.stderr), (0 if ok else 2, b"REQUEST task focus 64\n" * requests), p.stdout)
        self.assertNotIn(b"456", p.stdout)
        self.assertNotIn(b"ActivityRecord", p.stdout)

    def test_modes(self):
        self.invoke("check", "settings", ok=True, POWER="SCREEN_STATE_OFF")
        self.invoke(GO, "settings", ok=True, requests=1)
        for bad in [[], [GO], ["resume", "settings"], [GO, "other"], [GO, "settings", "x"],
                    [GO, "settings;wrong"], ["check", "settings", "extra"]]:
            self.invoke(*bad)

    def test_wrong_state(self):
        for change in [dict(FW="1.75"), dict(OWNER="10"), dict(LOCK="true"), dict(POWER="SCREEN_STATE_OFF"),
                       dict(LIVE="457"), dict(ICON="spoof/.Settings"), dict(TOP=ACT + "Other"),
                       dict(FULL=ACT + "Spoof"), dict(BROKEN="activity"), dict(BROKEN="stack"),
                       dict(BROKEN="policy"), dict(ACTIVITIES=DATA+"\n"+DATA), dict(ACTIVITIES="")]:
            with self.subTest(change=change):
                self.invoke(GO, "settings", **change)

    def test_invalid_task(self):
        for a, b in [("sz=1", "sz=2"), ("u0 ", "u1 "), ("#64", "#64;"), ("#64", "#0"),
                     ("#64", "#1000000000"), ("#0:", "#2:"), (" U=0", " U=1"),
                     ("standard", "home"), ("fullscreen", "pinned"), ("finishing=false", "finishing=true"),
                     ("456:", "456:x"), ("STOPPED", "PAUSED"), ("mAppStopped=true", "mAppStopped=false"),
                     ("visible=false", "visible=true"), ("t64}", "t65}"), ("app=ProcessRecord", "app=dead")]:
            with self.subTest(field=a):
                self.invoke(GO, "settings", ACTIVITIES=DATA.replace(a,b))

    def test_no_retry(self):
        for code in ("1", "2"):
            self.invoke(GO, "settings", requests=1, FAIL=code)


if __name__ == "__main__":
    unittest.main()
