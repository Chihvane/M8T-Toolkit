"""Offline tests for Run-M8T.cmd. Run with Python 3 on Windows.

The test ADB is a private .NET console stub. The real adb.exe is never called.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
STUB = r"""
using System;
using System.IO;
class FakeBridge {
    static int Main(string[] args) {
        foreach (string key in new[] {
            "ANDROID_SERIAL", "ADB_SERVER_SOCKET",
            "ANDROID_ADB_SERVER_ADDRESS", "ANDROID_ADB_SERVER_PORT"
        }) if (Environment.GetEnvironmentVariable(key) != null) return 93;
        File.AppendAllText("args.txt", String.Join(" ", args) + "\n");
        using (Stream f = File.Create("stdin.bin")) Console.OpenStandardInput().CopyTo(f);
        return Int32.Parse(Environment.GetEnvironmentVariable("FAKE_RC"));
    }
}
"""


@unittest.skipUnless(os.name == "nt", "requires Windows CMD and Windows PowerShell 5")
class WindowsLauncher(unittest.TestCase):
    def setUp(self):
        work = ROOT / ".work"
        work.mkdir(exist_ok=True)
        td = tempfile.TemporaryDirectory(dir=work, prefix="M8T & 测试! ")
        self.addCleanup(td.cleanup)
        self.folder = Path(td.name)
        self.system32 = Path(os.environ["SystemRoot"]) / "System32"
        self.tools = self.folder / "platform-tools"
        self.tools.mkdir()
        (self.folder / "adb").mkdir()
        shutil.copyfile(ROOT / "Run-M8T.cmd", self.folder / "Run-M8T.cmd")
        self.script = self.folder / "adb" / "m8t.sh"
        shutil.copyfile(ROOT / "adb" / "m8t.sh", self.script)
        self.args_file = self.folder / "args.txt"

    def stub(self, directory):
        (self.folder / "FakeBridge.cs").write_text(STUB, encoding="ascii")
        subprocess.run(
            [
                str(self.system32 / "WindowsPowerShell/v1.0/powershell.exe"),
                "-NoProfile", "-NonInteractive", "-Command",
                "$ErrorActionPreference='Stop'; Add-Type -Path FakeBridge.cs "
                "-OutputAssembly fake.exe -OutputType ConsoleApplication",
            ],
            cwd=self.folder, check=True, timeout=30,
        )
        (self.folder / "fake.exe").rename(directory / "adb.exe")

    def invoke(self, command, *, expected=0, rc=0, search=None):
        env = dict(os.environ)
        env.update(
            PATH=str(search or self.folder / "empty"),
            FAKE_RC=str(rc),
            ERRORLEVEL="99",
            ANDROID_SERIAL="mock",
            ADB_SERVER_SOCKET="mock",
            ANDROID_ADB_SERVER_ADDRESS="mock",
            ANDROID_ADB_SERVER_PORT="mock",
        )
        self.args_file.unlink(missing_ok=True)
        launch = subprocess.run(
            [str(self.system32 / "cmd.exe"), "/d", "/v:off", "/c", "Run-M8T.cmd", *command],
            cwd=self.folder, env=env, input=b"\r\n", capture_output=True, timeout=20,
        )
        self.assertEqual(launch.returncode, expected, (launch.stdout, launch.stderr))
        return launch.stdout

    def sent(self, action):
        self.assertEqual(self.args_file.read_text(), f"-d shell -T sh -s -- {action}\n")
        self.assertEqual((self.folder / "stdin.bin").read_bytes(), self.script.read_bytes())

    def test_default_and_actions(self):
        self.stub(self.tools)
        self.assertNotIn(b"\r", self.script.read_bytes(), "m8t.sh needs LF line endings")
        self.invoke([])
        self.sent("check")
        for action in ("check", "firmware", "status", "apply", "restore"):
            self.invoke([action])
            self.sent(action)
        self.invoke(["status"], expected=17, rc=17)
        self.sent("status")

    def test_separate_scripts(self):
        self.stub(self.tools)
        self.invoke(["cache-check"],expected=2)
        self.assertFalse(self.args_file.exists())
        for tool,actions in (("cache",("check","restore")), ("art",("check",))):
            self.script=self.folder / "adb" / (tool+".sh")
            shutil.copyfile(ROOT / "adb" / (tool+".sh"),self.script)
            for action in actions:
                output=self.invoke([tool+"-"+action])
                self.sent(action)
                self.assertNotIn(b"system animations",output)
        for action in ("cache-apply","early","art-optimize","cache-restore extra"):
            self.assertNotIn(b"cache-early", self.invoke([action], expected=2))
            self.assertFalse(self.args_file.exists())

    def test_retired_cache_action_never_calls_adb(self):
        # Reject even when neither the script nor the bridge has been extracted.
        self.assertIn(b"cache-early is retired", self.invoke(["cache-early"], expected=2))
        self.stub(self.tools)
        shutil.copyfile(ROOT / "adb" / "cache.sh", self.folder / "adb" / "cache.sh")
        for action in ("cache-early", "CACHE-EARLY", "Cache-Early"):
            with self.subTest(action=action):
                out = self.invoke([action], expected=2)
                self.assertIn(b"cache-early is retired", out)
                self.assertIn(b"cache-check", out)
                self.assertIn(b"marker and override match", out)
                self.assertIn(b"cache-restore", out)
                self.assertFalse(self.args_file.exists())
                self.assertFalse((self.folder / "stdin.bin").exists())

    def test_cache_exit_history_is_opt_in(self):
        self.stub(self.tools)
        cache = self.folder / "adb" / "cache.sh"
        shutil.copyfile(ROOT / "adb" / "cache.sh", cache)
        notice = b"Read-only summary of historical exit counts for eight music players"
        self.assertNotIn(notice, self.invoke([]))
        self.sent("check")
        self.script = cache
        self.assertNotIn(notice, self.invoke(["cache-check"]))
        self.sent("check")
        self.assertIn(notice, self.invoke(["cache-exits"]))
        self.sent("exits")
        self.invoke(["CACHE-EXITS"], expected=17, rc=17)
        self.sent("exits")
        for args in (["exits"], ["cache-exits", "restore"], ["cache-exits", ""]):
            self.assertIn(b"cache-exits is optional", self.invoke(args, expected=2))
            self.assertFalse(self.args_file.exists())

    def test_missing_or_bad_input(self):
        self.assertIn(b"Missing adb.exe", self.invoke(["check"], expected=2))
        self.stub(self.tools)
        for args in (["anything"], ["apply", "restore"], ["apply", ""], ["check & echo hello"]):
            self.assertIn(b"Usage:", self.invoke(args, expected=2))
            self.assertFalse(self.args_file.exists())
        self.script.unlink()
        self.assertIn(b"Missing adb", self.invoke(["apply"], expected=2))
        self.assertFalse(self.args_file.exists())

    def test_path_fallback(self):
        alternate = self.folder / "trusted"
        alternate.mkdir()
        self.stub(alternate)
        self.invoke(["check"], search=alternate)
        self.sent("check")


if __name__ == "__main__":
    unittest.main()
