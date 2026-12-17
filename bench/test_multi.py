"""Offline fixtures for multi.py. No USB connection or real process queries."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import Mock, patch

from frames import Invalid
import multi


HW = "Shanling M8T\nShanling_M8T\n33\n1.76\n0\n100"
SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("bash") or "/bin/bash"))


def discovery(*indices):
    entries = [f"active {73000+i}" if i in indices else "absent" for i in range(8)]
    return "\n".join(["asleep", *entries, "asleep", "complete"])


def sample(i, t):
    pid = 73000 + i
    ticks = 100 + (20 + i) * t
    uid = 14000 + i
    return f"""asleep
uid {uid}
up {3000+t}.01
proc {pid} 2900 {ticks}
thread {pid} 2900 {t*100000000} {t*100}
thread {pid+10} 2901 {t*10000000} {t*90}
thread {pid+20} 2902 {t*20000000} {t*110}
thread {pid+30} 2903 {t*10000000} {t*80 if t < 30 else t*100}
proc {pid} 2900 {ticks}
up {3000+t}.03
asleep
uid {uid}
complete"""


def fixture(*indices):
    rows = [HW]
    for t in (0, 15, 30):
        rows.append(discovery(*indices))
        rows.extend(sample(i, t) for i in indices)
    return rows + [discovery(*indices), HW]


class MultiTest(unittest.TestCase):
    def test_all_active_interleaved(self):
        rows = fixture(*range(8))
        # The second player's device timestamps differ from the first player's.
        rows[12] = sample(1, 14)
        read = Mock(side_effect=rows)
        with patch("multi.time.monotonic", side_effect=[50, 53, 69]), patch("multi.time.sleep") as sleep:
            result = multi.run(read)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [12, 11])
        sweep = [multi.DISCOVER] + [multi.READ.replace("PLAYER", s) for s in multi.PACKAGES]
        self.assertEqual([c.args[0] for c in read.call_args_list],
                         [multi.IDENTITY] + sweep * 3 + [multi.DISCOVER, multi.IDENTITY])
        sections = result.split("\n\n")
        self.assertEqual(len(sections), 8)
        for i, pkg in enumerate(multi.PACKAGES):
            self.assertTrue(sections[i].startswith(multi.PLAYERS[pkg] + "\n"))
            self.assertIn(f"主进程平均占单核 {20+i}.00%", sections[i])
            self.assertIn("主线程  单核 10.00%", sections[i])
            self.assertIn("有 2 条，合计单核 3.00%", sections[i])
            for sensitive in [pkg, str(73000 + i), str(14000 + i)]:
                self.assertNotIn(sensitive, result)

    @patch("multi.time.sleep")
    def test_only_selected_main_processes(self, sleep):
        read = Mock(side_effect=fixture(2, 6))
        result = multi.run(read)
        self.assertEqual(result.count("主进程平均"), 2)
        self.assertNotIn("简洁版", result)
        self.assertNotIn("山灵音乐", result)
        for i, pkg in enumerate(multi.PACKAGES):
            command = multi.READ.replace("PLAYER", pkg)
            self.assertEqual(sum(c.args[0] == command for c in read.call_args_list), 3 if i in (2, 6) else 0)

    def test_nothing_active(self):
        read = Mock(side_effect=[HW, discovery()])
        result = multi.run(read)
        self.assertEqual(read.call_count, 2)
        self.assertIn("没有检测到", result)
        self.assertNotIn("%", result)

    def test_reject_malformed_discovery(self):
        good = discovery(0, 2)
        for bad in ("", good[:-5], good + "\ncomplete", good.replace("73000", "73002"),
                    good.replace("73000", "73000 300"), good.replace("73000", "0"),
                    good.replace("absent", ""), good.replace("73000", "8" * 5000),
                    good.replace("asleep", "awake"), good.replace("asleep\ncomplete", "complete")):
            with self.assertRaises(Invalid):
                multi.active(bad)

    @patch("multi.time.sleep")
    def test_abort_whole_scan_on_error(self, sleep):
        # Rows for two applications: identity, [discovery, A, B] x3, discovery, identity.
        for index, value in [
            (0, HW.replace("1.76", "1.75")), (0, HW.replace("100", "0")),
            (2, sample(2, 0)), (3, sample(1, 0).replace("asleep", "awake")),
            (4, discovery(1)), (5, sample(0, 15).replace("14000", "14001")),
            (6, sample(1, 15).replace("2900", "1800")), (7, discovery(0, 1, 3)),
            (8, sample(0, 30).replace(" 2700\n", " 1\n")), (9, sample(1, 39)),
            (9, "incomplete"), (9, Invalid("USB")), (10, discovery(0, 1).replace("73001", "111")),
            (11, HW.replace("\n0\n", "\n2\n")),
        ]:
            rows = fixture(0, 1)
            rows[index] = value
            output = StringIO()
            with self.subTest(index=index), self.assertRaises(Invalid), redirect_stdout(output):
                multi.run(Mock(side_effect=rows))
            self.assertEqual(output.getvalue(), "")

    @unittest.skipUnless(SHELL.is_file(), "requires Bash or Git Bash")
    def test_discovery_shell(self):
        def execute(pidof, state="Asleep"):
            preface = (f"pidof() {{ {pidof}; }}\n"
                       f"dumpsys() {{ echo '  mWakefulness={state}'; }}\n")
            return subprocess.run([str(SHELL), "--noprofile", "--norc"], capture_output=True, text=True,
                                  input=preface + multi.DISCOVER + "\n", timeout=10)

        valid = execute('if [ "$1" = com.tencent.qqmusic ]; then echo 73006; else return 1; fi')
        self.assertEqual(valid.returncode, 0)
        self.assertEqual(valid.stdout.strip(), discovery(6))
        for cmd in ("return 2", "echo 23 24", "echo 23; return 1", "return 0", "echo abc"):
            self.assertNotEqual(execute(cmd).returncode, 0)
        self.assertNotEqual(execute("return 1", "Awake").returncode, 0)


if __name__ == "__main__":
    unittest.main()
