"""Synthetic event tests. Never connect to a device."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from frames import Invalid
import launch_history as hist

APP = "com.android.settings"
IDENTITY = "Shanling M8T\nShanling_M8T\n33\n1.76\n0"
SAMPLE = "100 S 8\n140 B 8\n600 D 527"
SHELL = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe" if os.name == "nt"
         else Path(shutil.which("sh") or "/bin/sh"))
FAKE = r"""
PATH=/usr/bin:/bin
pidof() { echo 777; }
logcat() {
  cat <<'LOG'
  1700000000.950 777 91 I am_proc_start: [0,901,1000,com.android.settings,next-top-activity,{secret}]
  1700000000.962 778 91 I am_proc_bound: [0,901,com.android.settings]
  1700000000.966 777 91 I am_proc_bound: [1,901,com.android.settings]
  1700000001.002 777 91 I am_proc_bound: [0,901,com.android.settings:service]
  1700000001.004 777 91 I am_proc_bound: [0,901,com.android.settings]
  1700000001.444 777 91 I wm_activity_launch_time: [0,99,com.android.settings.other/.Other,999]
  1700000001.460 777 91 I wm_activity_launch_time: [0,99,com.android.settings/.SensitiveName,530]
  1700000002.000 777 91 I am_proc_start: [0,901,1000,com.android.settings,service,{secret}]
  1700000002.038 777 91 I am_proc_bound: [0,901,com.android.settings]
  1700000002.360 777 91 I wm_activity_launch_time: [0,98,com.android.settings/.Another,370]
LOG
}
"""


class HistoryTest(unittest.TestCase):
    def test_menu(self):
        for i, pkg in enumerate(hist.TARGETS, 1):
            self.assertEqual(hist.choose(lambda _: str(i), lambda _: None), pkg)
        self.assertIsNone(hist.choose(lambda _: "", lambda _: None))

    def test_menu_does_not_take_shell_input(self):
        for bad in ["0", "-1", "1;echo BAD", "99999", "2.0", "03", "4\n1"]:
            with self.assertRaises(Invalid):
                hist.choose(lambda _: bad, lambda _: None)

    def test_on_device_filter(self):
        env = {k: v for k, v in os.environ.items() if k not in ("ENV", "BASH_ENV")}
        out = subprocess.run([str(SHELL)], input=FAKE + hist.command(APP) + "\n",
                             capture_output=True, timeout=8, text=True, env=env, check=True)
        self.assertEqual(out.stderr, "")
        self.assertEqual(out.stdout.splitlines(), [
            "0 S 1", "54 B 1", "510 D 530", "1050 X 2", "1088 B 2", "1410 D 370"])
        self.assertEqual(hist.parse(out.stdout), [(530, 54), (370, None)])

    def test_matching(self):
        events = SAMPLE + "\n650 D 40\n700 S 9\n724 B 9\n990 D 296"
        self.assertEqual(hist.parse(events), [(527, 40), (40, None), (296, 24)])

    def test_ambiguous(self):
        for events in ["100 B 8", "100 S 8", "100 B 8\n125 S 8", "100 S 8\n125 B 9",
                       "100 X 8\n125 B 8", "100 S 8\n125 B 8\n126 B 8",
                       "100 S 8\n101 S 9\n120 B 9", "100 S 0\n120 B 0",
                       "10 S 8\n120 B 8", "100 S 8\n120 B 8\n150 X 9"]:
            with self.subTest(events=events):
                self.assertEqual(hist.parse(events + "\n600 D 527"), [(527, None)])

    def test_fail_closed(self):
        for text in ("100 S 1\n50 D 116", "x", "235 D 600001", "12 D 3\n" * 241,
                     "1 D 17\nbad", "2 D -1", "3 B 124 /unwanted/path", "0 D 1.5"):
            with self.assertRaises(Invalid):
                hist.parse(text)

    def test_overlap_and_truncation(self):
        self.assertEqual(hist.parse("100 X 1\n150 D 100\n170 S 2\n180 B 2\n200 D 120"),
                         [(100, None), (120, None)])
        self.assertEqual(hist.parse(SAMPLE + "\n700 D 30" * 237)[0], (527, None))
        self.assertEqual(hist.parse("100 D 50\n100 S 1\n110 B 1\n200 D 100")[-1], (100, None))

    def test_scope(self):
        calls = []

        def read(cmd):
            calls.append(cmd)
            return IDENTITY if cmd == hist.DEVICE else SAMPLE

        with self.assertRaises(Invalid):
            hist.report(read, APP + "; echo BAD")
        self.assertFalse(calls)
        self.assertEqual(hist.report(read, APP), [(527, 40)])
        self.assertEqual(len(calls), 2)
        self.assertIn('logcat -d -b events', calls[1])
        self.assertIn('pkg="' + APP + '"', calls[1])
        self.assertNotIn('@TARGET@', calls[1])

    def test_model_guard(self):
        for name in ("1.77", "1.76\n1", "1.7"):
            with self.assertRaises(Invalid):
                hist.report(lambda _: IDENTITY.replace("1.76", name), APP)

    def test_render(self):
        self.assertIn("没有可用", hist.render(APP, hist.parse("")))
        table = hist.render(APP, [(55555, 100)] + [(210, None), (180, 40)] * 6)
        self.assertNotIn("55555", table)
        self.assertIn("6 条首次显示耗时中位数为 180 ms", table)
        self.assertNotIn(APP, table)
        self.assertEqual(table.count(' | 未确认 | '), 6)


if __name__ == '__main__':
    unittest.main()
