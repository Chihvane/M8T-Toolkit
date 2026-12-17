"""Offline fixtures for thread_load.py. No ADB calls."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from frames import Invalid
import thread_load as tl


SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("bash") or "/bin/bash"))
PKG = "com.tencent.qqmusic"
HW = "Shanling M8T\nShanling_M8T\n33\n1.76\n0\n100"


def sample(t):
    return f"""asleep
uid 10123
up {2000+t}.10
proc 1234 4500 {400+t*40}
thread 1234 4500 {10**12+t*10**8} {t*100}
thread 1235 4501 {t*10**7} {t*90}
thread 1236 4502 {t*10**7} {t*110}
thread 1237 4503 {t*10**7} {t*80}
proc 1234 4500 {402+t*40}
up {2000+t}.20
asleep
uid 10123
complete"""


class ThreadTest(unittest.TestCase):
    def test_midpoint_and_weighted_results(self):
        points = [tl.parse(sample(t)) for t in (0, 14, 30)]
        self.assertEqual(points[0].ms, 2000150)
        self.assertEqual(points[0].ticks, 401)
        report = tl.summary(points, 100)
        self.assertIn("主进程平均占单核 40.00%", report)
        self.assertIn("主线程  单核 10.00%  调度 100.0", report)
        self.assertIn("共 3 条", report)
        self.assertIn("有 2 条，合计单核 2.00%  调度 200.0", report)
        self.assertNotIn("1234", report)
        self.assertNotIn("10123", report)

    def test_both_windows_required(self):
        # 80/s then 120/s averages to 100/s, but misses the band twice.
        c = sample(30).replace(" 2400\n", " 3000\n")
        points = list(map(tl.parse, [sample(0), sample(15), c]))
        self.assertIn("有 2 条", tl.summary(points, 100))

    def test_new_worker_and_missing_worker(self):
        b = sample(15).replace("1235 4501", "1235 4600")
        c = "\n".join(row for row in sample(30).splitlines() if "1236" not in row)
        report = tl.summary(list(map(tl.parse, [sample(0), b, c])), 100)
        self.assertIn("共 1 条", report)
        self.assertIn("有 0 条", report)

    def test_corrupt_counters_or_wrong_identity(self):
        b = sample(15)
        for data in ("", b[:-3], b.replace("asleep", "awake"), b.replace("4500", "4400", 1),
                     b.replace("10123", "10124", 1), b.replace("10123", "2000"),
                     b.replace("1237", "1236"), b.replace("1235", "0"),
                     b.replace("thread 1234", "thread 1240"), b.replace("2015.20", "2019.20"),
                     b.replace("2015.20", "2014.20"), b.replace("1236", "9" * 4800),
                     b.replace("thread 1236", "thread !"), b.replace("4501", "4400")):
            with self.assertRaises(Invalid):
                tl.parse(data)

    def test_restart_or_rollback(self):
        a = tl.parse(sample(15))
        c = sample(30)
        for data in (sample(14), sample(36), c.replace("1234", "1200"),
                     c.replace("10123", "10124"), c.replace("4500", "4499"),
                     c.replace("1600", "600").replace("1602", "602"),
                     c.replace(" 2700\n", " 100\n"), c.replace(" 300000000 ", " 0 ")):
            with self.assertRaises(Invalid):
                tl.compare(a, tl.parse(data))
        with self.assertRaises(Invalid):
            tl.summary([a], 100)
        with self.assertRaises(Invalid):
            tl.summary([a, a, a], 0)

    def test_reject_before_sampling(self):
        fake = Mock()
        for pkg in (PKG + ";echo", PKG + ":service", PKG + "\n", ""):
            with self.assertRaises(Invalid):
                tl.run(fake, pkg)
        fake.assert_not_called()
        for hw in (HW.replace("1.76", "1.70"), HW.replace("\n0\n", "\n1\n"),
                   HW.replace("100", "0"), HW.replace("100", "9" * 4800)):
            fake = Mock(return_value=hw)
            with self.assertRaises(Invalid):
                tl.run(fake, PKG)
            fake.assert_called_once_with(tl.IDENTITY)

    @patch("thread_load.time.sleep")
    def test_supported_players(self, sleep):
        self.assertEqual(len(tl.PLAYERS), 8)
        for pkg in tl.PLAYERS:
            fake = Mock(side_effect=[HW, sample(0), sample(15), sample(30)])
            output = StringIO()
            with redirect_stdout(output):
                tl.run(fake, pkg)
            self.assertIn(tl.PLAYERS[pkg], output.getvalue())
            self.assertNotIn("10123", output.getvalue())
            self.assertEqual([c.args[0] for c in fake.call_args_list],
                             [tl.IDENTITY] + [tl.READ.replace("PLAYER", pkg)] * 3)
        self.assertEqual(sleep.call_count, 16)

    @unittest.skipUnless(SHELL.is_file(), "requires Bash or Git Bash")
    def test_shell_filter(self):
        fake = """pidof() { echo 1234; }
dumpsys() { echo '  mWakefulness=Asleep'; }
"""
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "proc/1234"
            p.mkdir(parents=True)
            (p.parent / "uptime").write_text("2001.20 2000.00\n", newline="\n")
            (p / "status").write_text("Uid: 10123 10123\n", newline="\n")
            for tid in [1234, 1235, 1236]:
                folder = p / "task" / str(tid)
                folder.mkdir(parents=True)
                line = f"{tid} (private ) name) S " + "0 " * 10 + "13 7 " + "0 " * 6 + "4500 0\n"
                (folder / "stat").write_text(line, newline="\n")
                if tid == 1234:
                    (p / "stat").write_text(line, newline="\n")
                if tid != 1236:  # A short-lived worker stopped before schedstat.
                    (folder / "schedstat").write_text("1030000000007 2 1001\n", newline="\n")
            command = tl.READ.replace("PLAYER", PKG).replace("/proc/", "proc/")
            out = subprocess.run([str(SHELL)], input=fake + command + "\n", cwd=temp,
                                 capture_output=True, text=True, timeout=10, check=True).stdout
            self.assertNotIn("private", out)
            point = tl.parse(out)
            self.assertEqual(point.ticks, 20)
            self.assertEqual(point.threads, {n: (4500, 1030000000007, 1001) for n in (1234, 1235)})


if __name__ == "__main__":
    unittest.main()
