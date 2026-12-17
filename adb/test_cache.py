"""Exercise cache.sh offline with synthetic Android services and directory metadata."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest

SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("sh") or "/bin/sh"))
SOURCE = Path(__file__).with_name("cache.sh").read_bytes()
FAKE = r"""
v=$init
live=$runtime
busy=no
deleted=no
id() { echo ID_QUERY >&2; echo "$shell_uid"; }
getprop() {
    case "$1" in
        ro.product.model) echo "$model" ;;
        ro.product.device) echo "$device" ;;
        ro.build.version.sdk) echo "$sdk" ;;
        ro.build.display.id) echo "$fw" ;;
        *) return 1 ;;
    esac
}
cmd() {
    [ "$*" = "activity get-current-user" ] || return 1
    echo "$user_id"
    [ "$fault" != user_error ]
}
sleep() { [ "$fault" != interrupt ]; }
dumpsys() {
    if [ "$1 $2" = "activity exit-info" ]; then
        [ "$3" = com.tencent.qqmusic ] || return 0
        echo 'ACTIVITY MANAGER PROCESS EXIT INFO (dumpsys activity exit-info)'
        echo "  package: $3"
        i=0
        for rec in "$3 reason=14 (FREEZER) subreason=20 (FREEZER BINDER TRANSACTION)" \
                   "$3:secret reason=14 (FREEZER) subreason=20 (FREEZER BINDER TRANSACTION)" \
                   "$3:secret reason=14 (FREEZER) subreason=19 (OTHER)" \
                   "$3 reason=10 (USER REQUESTED) subreason=21 (FORCE STOP)"; do
            echo "    ApplicationExitInfo #$i:"
            echo "      timestamp=secret pid=999"
            echo "      process=$rec status=0"
            echo "      importance=400 description=private"
            i=$((i+1))
        done
        case "$fault" in
            other) echo "  package: other" ;;
            failed) return 1 ;;
            timeout) echo 'DUMP TIMEOUT' ;;
            truncated) echo '    ApplicationExitInfo #4:' ;;
            foreign) echo '    ApplicationExitInfo #4:'
                     echo "      process=${3}another reason=14 (FREEZER) subreason=20 (FREEZER BINDER TRANSACTION)" ;;
        esac
        return 0
    fi
    [ "$*" = "activity settings" ] || return 1
    echo "  use_freezer=$enabled"
    echo "  freeze_debounce_timeout=$live"
    case "$fault" in
        runtime_error) return 1 ;;
        duplicate_runtime) echo "  freeze_debounce_timeout=$live" ;;
        conflicting) echo '  use_freezer=false' ;;
        timeout) echo 'DUMP TIMEOUT' ;;
    esac
}
device_config() {
    [ "$2" = activity_manager_native_boot ] || return 1
    case "$1" in
        get)
            [ "$3" = freeze_debounce_timeout ] || return 1
            echo "$v"
            [ "$fault" != get_error ] ;;
        list)
            echo 'another_setting=1'
            if [ "$v" != null ] || [ "$fault" = literal ]; then
                echo "freeze_debounce_timeout=$v"
            fi
            case "$fault" in
                list_error) return 1 ;;
                mismatch) echo 'freeze_debounce_timeout=90000' ;;
                duplicate) echo "freeze_debounce_timeout=$v" ;;
                malformed) echo 'unavailable' ;;
            esac ;;
        delete)
            echo "MUT DELETE $*" >&2
            [ "$*" = "delete activity_manager_native_boot freeze_debounce_timeout" ] || return 1
            [ "$busy" = yes ] && [ "$fault" != denied ] || return 1
            deleted=yes
            case "$fault" in
                unchanged) return 0 ;;
                slow) v=null ;;
                replaced) v=90000; live=90000 ;;
                *) v=null; live=600000 ;;
            esac ;;
        *) echo "MUT UNEXPECTED $*" >&2; return 1 ;;
    esac
}
plain_dir() {
    case "$1" in
        "$lock") [ "$busy" = yes ] ;;
        "$marker") [ "$saved" = yes ] ;;
        *) return 1 ;;
    esac
}
stat() {
    case "$2" in
        %u:%a)
            if [ "$3" = "$marker" ]; then echo "$owner"
            elif [ "$fault" = unsafe_lock ]; then echo '2000:777'
            else echo '2000:700'; fi ;;
        %d:%i)
            if [ "$3" = "$lock" ]; then echo '50:12'
            elif [ "$fault" = swapped ] && [ "$busy" = yes ]; then echo '50:99'
            elif [ "$fault" = swapped_after ] && [ "$deleted" = yes ]; then echo '50:33'
            else echo '50:11'; fi ;;
        *) return 1 ;;
    esac
}
ls() {
    [ "$1" = -A ] || return 1
    [ "$2" = "$marker" ] || return 0
    case "$fault" in
        hidden) echo .hidden ;;
        newline) printf '\n' ;;
        unreadable) return 1 ;;
    esac
}
mkdir() {
    echo "MUT MKDIR $*" >&2
    [ "$*" = "$lock" ] && [ "$fault" != locked ] || return 1
    busy=yes
    case "$fault" in
        changed) v=90000; live=90000 ;;
        acquired) v=120000; live=120000 ;;
        interrupted_lock) kill -HUP "$$" ;;
        lost) saved=no ;;
        different_user) user_id=1 ;;
    esac
}
rmdir() {
    echo "MUT RMDIR $*" >&2
    case "$*" in
        "$lock") busy=no ;;
        "$marker")
            [ "$v" = null ] && [ "$live" = 600000 ] && [ "$fault" != keep ] || return 1
            saved=no; echo RELEASE ;;
        *) return 1 ;;
    esac
}
"""

LEGACY = dict(init="120000", runtime="120000", saved="yes")
TARGET = "MUT DELETE delete activity_manager_native_boot freeze_debounce_timeout"
LOCK = "/data/local/tmp/m8t-cache-v1-lock"
MARKER = "/data/local/tmp/m8t-cache-v1-absent-600000"


class Cache(unittest.TestCase):
    def invoke(self, *args, ok=True, **kwargs):
        self.assertNotIn(b"\r", SOURCE)
        src = SOURCE.decode().replace("PATH=/system/bin:/system/xbin", "PATH=/usr/bin:/bin")
        end = 'main "$@" </dev/null 2>/dev/null'
        self.assertEqual(src.count(end), 1)
        src = src.replace(end, FAKE + '\nmain "$@" </dev/null')
        env = dict(os.environ, init="null", runtime="600000", enabled="true",
                   fw="1.76", saved="no", fault="", shell_uid="2000", user_id="0",
                   model="Shanling M8T", device="Shanling_M8T", sdk="33", owner="2000:700")
        for key in ("ENV", "BASH_ENV"):
            env.pop(key, None)
        env.update(kwargs)
        result = subprocess.run([str(SHELL), "-s", "--", *args], input=src.encode(), env=env,
                                timeout=20, capture_output=True)
        text = (result.stdout + result.stderr).decode()
        self.assertEqual(result.returncode == 0, ok, text)
        self.assertNotIn("MUT UNEXPECTED", text)
        self.assertNotIn("MUT MKDIR " + MARKER, text)
        return text

    def test_read_only(self):
        for args in ((), ("check",), ("--", "check")):
            text = self.invoke(*args)
            self.assertIn("Stock 600000 ms", text)
            self.assertNotIn("MUT", text)
        text = self.invoke("check", **LEGACY)
        self.assertIn("120000 ms", text)
        self.assertIn("Restore marker present", text)
        self.assertNotIn("MUT", text)
        text = self.invoke("check", init="120000", runtime="120000")
        self.assertIn("120000 ms", text)
        self.assertNotIn("Restore marker present", text)
        self.assertIn("Unknown origin", text)
        self.assertNotIn("MUT", text)

    def test_exit_counts_require_opt_in_and_exclude_identifiers(self):
        text = self.invoke("exits")
        self.assertIn("qqmusic records 4 freezer 3 binder_main 1 binder_other 1", text)
        self.assertEqual(text.count(" unavailable"), 7)
        self.assertNotRegex(text, "com[.]|pid=|secret|private|MUT")
        self.assertNotIn("qqmusic", self.invoke("check"))
        for args in (("exits", "com.example"), ("exits", "restore")):
            self.assertNotRegex(self.invoke(*args, ok=False), "qqmusic|MUT")
        self.assertNotRegex(self.invoke("exits", ok=False, fw="1.75"), "qqmusic|MUT")

    def test_incomplete_exit_history_is_not_zero(self):
        text = self.invoke("exits", fault="foreign")
        self.assertIn("qqmusic records 4 freezer 3 binder_main 1 binder_other 1", text)
        self.assertNotRegex(text, "another|com[.]|private")
        for fault in ("other", "failed", "timeout", "truncated"):
            with self.subTest(fault=fault):
                text = self.invoke("--", "exits", fault=fault)
                self.assertIn("qqmusic unavailable", text)
                self.assertNotRegex(text, "records 4|MUT|private")

    def test_retired_before_any_device_call(self):
        for args in (("early",), ("--", "early")):
            for state in ({}, LEGACY, {"fw": "1.75"}):
                text = self.invoke(*args, ok=False, **state)
                self.assertIn("retired", text)
                self.assertNotRegex(text, "MUT|ID_QUERY")
        for args in (("early", "ignore"), ("restore", "extra"), ("put",)):
            self.assertNotIn("MUT", self.invoke(*args, ok=False, **LEGACY))
        self.assertNotRegex(SOURCE.decode(), r"\bdevice_config\s+(put|reset|set_sync_disabled_for_tests)\b")

    def test_restores_only_owned_override(self):
        text = self.invoke("--", "restore", **LEGACY)
        self.assertEqual(text.count(TARGET), 1)
        self.assertIn("MUT MKDIR " + LOCK, text)
        self.assertIn("MUT RMDIR " + LOCK, text)
        self.assertIn("MUT RMDIR " + MARKER, text)
        self.assertIn("RELEASE", text)
        self.assertIn("Stock 600000 ms", text)

    def test_interrupted_after_delete(self):
        text = self.invoke("restore", saved="yes")
        self.assertIn("RELEASE", text)
        self.assertIn("Stock 600000 ms", text)
        self.assertNotIn("MUT DELETE", text)
        for options in (dict(fault="literal"), dict(runtime="120000"), dict(enabled="false"),
                        dict(fault="list_error"), dict(fault="acquired"), dict(fault="swapped")):
            with self.subTest(options=options):
                text = self.invoke("restore", saved="yes", ok=False, **options)
                self.assertNotRegex(text, "DELETE|RELEASE")

    def test_identity_and_marker_are_required(self):
        for options in (dict(fw="1.75"), dict(model="Shanling M8"), dict(device="M8T"),
                        dict(sdk="34"), dict(shell_uid="0"), dict(user_id="10"),
                        dict(fault="user_error"), dict(saved="no"), dict(owner="0:700"),
                        dict(owner="2000:750"), dict(fault="hidden"), dict(fault="newline"),
                        dict(fault="unreadable")):
            with self.subTest(options=options):
                text = self.invoke("restore", ok=False, **(LEGACY | options))
                self.assertNotIn("MUT", text)

    def test_conflicts_and_ambiguous_reads(self):
        for options in (dict(init="15000"), dict(init="30000"), dict(init="600000"),
                        dict(runtime="600000"), dict(enabled="false"), dict(fault="get_error"),
                        dict(fault="list_error"), dict(fault="mismatch"), dict(fault="duplicate"),
                        dict(fault="malformed"), dict(fault="runtime_error"),
                        dict(fault="duplicate_runtime"), dict(fault="conflicting"), dict(fault="timeout")):
            with self.subTest(options=options):
                text = self.invoke("restore", ok=False, **(LEGACY | options))
                self.assertNotIn("MUT", text)

    def test_lock_and_concurrent_changes(self):
        for fault in ("locked", "unsafe_lock", "interrupted_lock", "swapped", "lost", "changed", "different_user"):
            with self.subTest(fault=fault):
                text = self.invoke("restore", ok=False, fault=fault, **LEGACY)
                self.assertNotRegex(text, "DELETE|RELEASE")
                if fault in ("locked", "unsafe_lock"):
                    self.assertNotIn("MUT RMDIR", text)
                else:
                    self.assertIn("MUT RMDIR " + LOCK, text)

    def test_unconfirmed_restore_keeps_marker(self):
        for fault in ("denied", "unchanged", "replaced", "slow", "interrupt", "swapped_after", "keep"):
            with self.subTest(fault=fault):
                text = self.invoke("restore", ok=False, fault=fault, **LEGACY)
                self.assertEqual(text.count(TARGET), 1)
                self.assertNotIn("RELEASE", text)
                self.assertIn("MUT RMDIR " + LOCK, text)
                self.assertNotIn("Stock 600000 ms", text)


if __name__ == "__main__":
    unittest.main()
