"""Offline fixtures for the optional M8T cluster counters."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

import cluster
from frames import Invalid, QQ, SETTINGS


SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("bash") or "/bin/bash"))
PID = 2351


def fixture(little=0, big=0, uid=1000, born=5790, run=0):
    header = [f"uid {uid}", f"born {born}"]
    out = header + [f"{100_000_000 + run} {50_000_000 + run // 10} 432"]
    for (name, rates), delta in zip(cluster.POLICIES, (little, big)):
        out.append(name)
        for index, freq in enumerate(rates):
            out.append(f"{freq} {100 + index + (delta if index == 7 else 0)}")
    return "\n".join(out + header + ["complete"]) + "\n"


def sample(**kwargs):
    return cluster.sample(lambda _: fixture(**kwargs), SETTINGS, PID)


class ClusterTests(unittest.TestCase):
    def test_two_groups_and_runtime(self):
        result = cluster.summary(sample(), sample(little=4, big=12, run=160_000_000))
        for value in ("160.00 ms", "16.00 ms", "小核 4 tick", "大核 12 tick", "75.0%", "取整"):
            self.assertIn(value, result)
        for identity in (str(PID), "5790", "1000", SETTINGS):
            self.assertNotIn(identity, result)

    def test_tiny_samples_suppress_ratios(self):
        for n in (0, 1, 15):
            result = cluster.summary(sample(), sample(big=n))
            self.assertIn("计数太少", result)
            self.assertNotIn("%", result)

    def test_commands_only_for_known_targets(self):
        read = Mock(return_value=fixture(uid=10100))
        for pkg, pid in ((QQ + ";exit", PID), (QQ, "12;exit"), ([], PID), (QQ, True),
                         (QQ, 0), (QQ, -1), (QQ, 2**31)):
            with self.assertRaises(Invalid):
                cluster.sample(read, pkg, pid)
        read.assert_not_called()
        cluster.sample(read, QQ, PID)
        read.assert_called_once_with(cluster.READ.replace("PACKAGE", QQ).replace("THREAD", str(PID)))
        with self.assertRaises(Invalid):
            cluster.sample(lambda _: fixture(uid=1000), QQ, PID)

    def test_incomplete_or_inconsistent_snapshots(self):
        s = fixture()
        for raw in ("", "DUMP ERROR", s[:-3], s.replace("uid 1000", "uid 1001", 1),
                    s.replace("born 5790", "born 5791", 1), fixture(born=0),
                    fixture(uid=110123), s.replace("cpu4", "cpu0"),
                    s.replace("2016000", "1804800"), s.replace("300000 100", "300000 -1"),
                    s.replace(" 432", " 42 28"), s.replace(" 432", " " + "1" * 5000)):
            with self.assertRaises(Invalid):
                cluster.sample(lambda _: raw, SETTINGS, PID)

    def test_changed_process_or_rolled_back_count(self):
        for changed in (sample(uid=10231), sample(born=5791), sample(little=20, big=-1),
                        sample(run=-1), cluster.sample(lambda _: fixture(), SETTINGS, 55)):
            with self.assertRaises(Invalid):
                cluster.summary(sample(), changed)

    @unittest.skipUnless(SHELL.is_file(), "requires Bash or Git Bash")
    def test_android_read_filters_names_and_checks_pid(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / f"proc/{PID}/task/{PID}"
            folder.mkdir(parents=True)
            rows = fixture().splitlines()
            stat = f"{PID} (sensitive ) name) S " + "0 " * 18 + "5790 0\n"
            for name, value in (("status", "Uid:\t1000\t1000\n"), ("stat", stat),
                                ("schedstat", rows[2] + "\n"),
                                ("time_in_state", "\n".join(rows[3:-3]) + "\n")):
                (folder / name).write_text(value, newline="\n")

            def simulate(command, pids=str(PID)):
                code = "pidof() { echo " + pids + "; }\n" + command.replace("/proc/", "proc/")
                output = subprocess.run([str(SHELL)], input=code, cwd=td, text=True,
                                        capture_output=True, timeout=10).stdout
                self.assertNotIn("sensitive", output)
                return output

            self.assertEqual(cluster.sample(simulate, SETTINGS, PID), sample())
            with self.assertRaises(Invalid):
                cluster.sample(lambda cmd: simulate(cmd, "2351 2352"), SETTINGS, PID)


if __name__ == "__main__":
    unittest.main()
