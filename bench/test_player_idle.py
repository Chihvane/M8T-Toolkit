"""Simulated devices and samples. No ADB calls."""
from contextlib import redirect_stdout
import csv
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import player_idle as idle
from frames import Invalid

HW = "Shanling M8T\nShanling_M8T\n33\n1.76\n0\n100"
PKG = "com.tencent.qqmusic"
SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("bash") or "/bin/bash"))
A = """root 1234 10123
up 2000.30
proc 1234 4500 400 0
proc 1277 4503 200 0
4 (FOREGROUND_SERVICE)
fg 1
screen Asleep
complete"""
B = """root 1234 10123
up 2015.30
proc 1277 4503 275 0
proc 1234 4500 1150 1
16 (CACHED_ACTIVITY)
fg 0
screen Asleep
complete"""


class IdleTest(unittest.TestCase):
    def test_menu(self):
        self.assertIsNone(idle.choose(lambda _: "", lambda _: None))
        for index, pkg in enumerate(idle.PLAYERS, 1):
            self.assertEqual(idle.choose(lambda _: str(index), lambda _: None), pkg)
        for invalid in ["0", "-1", "9", "1;echo", "abcdef"]:
            with self.assertRaises(Invalid):
                idle.choose(lambda _: invalid, lambda _: None)

    def test_unequal_windows(self):
        a, b = map(idle.parse, (A, B))
        c = idle.parse(B.replace("2015.30", "2045.30").replace("275 0", "275 1"))
        report = idle.summary([a, b, c], 100)
        self.assertIn("主进程 16.67%  其他进程 1.67%  合计 18.33%", report)
        self.assertIn("全部冻结的采样点 1/3", report)
        with self.assertRaises(Invalid):
            idle.summary([a, idle.parse(B.replace("4503", "4504")), c], 100)

    def test_anonymous_windows(self):
        data = Path(__file__).resolve().parents[1] / "docs/measurements/player_idle.csv"
        with data.open(encoding="ascii", newline="") as f:
            csvrows = csv.reader(f)
            self.assertEqual(next(csvrows), ["series", "wait_s", "elapsed_ms", "main_ticks", "other_ticks",
                                              "main_frozen", "other_frozen"])
            rows = [(r[0], *map(int, r[1:])) for r in csvrows]
        self.assertEqual(len(rows), 122)
        for label, wait, count, ms, expected in [
                ("A", 120, 13, 182825, [51.979, 4.961, 56.940]),
                ("B", 30, 41, 200020, [36.616, 2.755, 39.371]),
                ("C", 15, 41, 200025, [33.286, 2.525, 35.811]),
                ("D", 120, 27, 130000, [46.123, 3.546, 49.669])]:
            samples = [r[2:] for r in rows if r[:2] == (label, wait)]
            self.assertEqual(len(samples), count)
            initial = int(label == "D")
            self.assertEqual(samples[0], (0, 0, 0, initial, initial))
            self.assertEqual(samples[-1][0], ms)
            for a, b in zip(samples, samples[1:]):
                self.assertTrue(a[0] < b[0] and a[1] <= b[1] and a[2] <= b[2])
                self.assertTrue(set(b[-2:]) <= {0, 1})
            self.assertEqual(any(r[3] and r[4] for r in samples), label != "A")
            main, other = samples[-1][1:3]
            self.assertEqual([round(n * 1000 / ms, 3) for n in (main, other, main+other)], expected)

    @unittest.skipUnless(SHELL.is_file(), "needs Bash or Git Bash")
    def test_device_filter(self):
        fake = r"""
pidof() { echo 1234; }
ps() {
    echo '1234 com.tencent.qqmusic'
    echo '1277 com.tencent.qqmusic:play'
    echo '1235 com.tencent.qqmusic.other'
    echo '1245 unrelated'
}
cmd() { echo '4 (FOREGROUND_SERVICE)'; }
dumpsys() {
    if [ "$1" = power ]; then echo '  mWakefulness=Asleep'; return; fi
    echo 'ACTIVITY MANAGER SERVICES (dumpsys activity services)'
    cat services
    if [ -f fail ]; then return 1; fi
}
"""
        command = (idle.READ.replace("PLAYER", PKG).replace("/proc/", "proc/")
                   .replace("/sys/fs/cgroup/", "cg/"))
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work/"proc").mkdir()
            (work/"proc/uptime").write_text("2000.30 9000\n")
            for pid, born, ticks in [(1234, 4500, 400), (1277, 4503, 200)]:
                p = work/f"proc/{pid}"
                p.mkdir()
                (p/"status").write_text("Uid: 10123 10123\n")
                (p/"stat").write_text(f"{pid} (x ) y) S "+"0 "*10+f"{ticks-7} 7 "+"0 "*6+f"{born} 0\n")
                c = work/f"cg/uid_10123/pid_{pid}"
                c.mkdir(parents=True)
                (c/"cgroup.events").write_text("populated 1\nfrozen 0\n")

            def sample(services):
                (work/"services").write_text(services, newline="\n")
                return subprocess.run([str(SHELL)], input=fake+command+"\n", cwd=d,
                                      text=True, capture_output=True, timeout=10, check=True).stdout

            records = ("  * ServiceRecord{redacted}\n    isForeground=true foregroundId=1\n"
                       "  * ServiceRecord{redacted2}\n    text=isForeground=true\n")
            self.assertEqual(sample(records).strip(), A)
            self.assertEqual(idle.parse(sample("  (nothing)\n")).fg, 0)
            for invalid in ("", records+"DUMP TIMEOUT\n"):
                with self.assertRaises(Invalid):
                    idle.parse(sample(invalid))
            (work/"fail").touch()
            with self.assertRaises(subprocess.CalledProcessError):
                sample(records)

    def test_separate_main_and_peer(self):
        a, b = map(idle.parse, [A, B])
        self.assertEqual(idle.change(a, b, 100), (50, 5))
        self.assertIn("冻结总数 1/2", idle.describe(b))
        self.assertIn("主进程冻结 1", idle.describe(b))

    def test_single_process(self):
        a, b = (idle.parse("\n".join(line for line in s.splitlines()
                                     if not line.startswith("proc 1277"))) for s in [A, B])
        self.assertEqual(idle.change(a, b, 100), (50, 0))

    def test_restarts_and_counter_changes(self):
        a = idle.parse(A)
        for sample in (B.replace("4503", "5001"), B.replace("1277", "1350"),
                       B.replace("275", "1"), B.replace("10123", "10124"),
                       B.replace("2015.30", "2000.20"), B.replace("2015.30", "2300.20"),
                       B.replace("proc 1277 4503 275 0\n", "")):
            with self.assertRaises(Invalid):
                idle.change(a, idle.parse(sample), 100)

    def test_missing_or_unexpected_data(self):
        for s in (A[:-3], "", A.replace("fg 1", "fg unknown"), A.replace("200 0", "200 2"),
                  A.replace("10123", "1000"), A.replace("proc 1277", "proc 1234"),
                  A.replace("root 1234", "root 7777"), A.replace("screen", "other")):
            with self.assertRaises(Invalid):
                idle.parse(s)

    def test_command_scope(self):
        with self.assertRaises(Invalid):
            idle.run(lambda _: self.fail("bad package reached device"), PKG+";exit", 15)
        for span in (0, 5, 17, 675):
            with self.assertRaises(Invalid):
                idle.run(lambda _: self.fail("bad time reached device"), PKG, span)
        seen = []
        with self.assertRaises(Invalid):
            idle.run(lambda cmd: seen.append(cmd) or HW.replace("1.76", "1.77"), PKG, 15)
        self.assertEqual(seen, [idle.IDENTITY])

    def test_render(self):
        stream = StringIO()
        steps = iter([HW, A, B])
        seen = []
        with redirect_stdout(stream), patch("player_idle.time.sleep"):
            idle.run(lambda cmd: seen.append(cmd) or next(steps), PKG, 15)
        self.assertEqual(seen, [idle.IDENTITY]+[idle.READ.replace("PLAYER", PKG)]*2)
        self.assertIn("合计 55.00%", stream.getvalue())
        self.assertIn("状态变化", stream.getvalue())
        for protected in ("1234", "1277", "10123", PKG):
            self.assertNotIn(protected, stream.getvalue())


if __name__ == "__main__":
    unittest.main()
