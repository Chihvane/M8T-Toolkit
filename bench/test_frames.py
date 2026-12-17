"""Synthetic fixtures only. No subprocess, device access or raw captures."""
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
import io
import os
from pathlib import Path

import frames as f


def fixture(rows='', total=9, pid=1, since=1, package=f.HOME, slow=0):
    return f"""** Graphics info for pid {pid} [{package}] **
Stats since: {since}ns
Total frames rendered: {total}
HISTOGRAM: 5ms={total-slow} 950ms=0 1000ms={slow} 4950ms=0
Window: Activity
Stats since: 999ns
Total frames rendered: 5
---PROFILEDATA---
Flags,FrameTimelineVsyncId,IntendedVsync,FrameCompleted,
{rows}
---PROFILEDATA---
"""


def row(start, duration=12, flag=0):
    return f'{flag},88,{start*f.NS},{(start+duration)*f.NS},\n'


def home(rows, **options):
    return f.parse(fixture(rows, **options), f.HOME)


def music(**options):
    return f.parse(fixture(package=f.QQ, **options), f.QQ)


BEFORE = row(500, 400) + row(950)
AFTER = BEFORE + row(1000, 31, 1) + row(1120, 154) + row(1700, 200)
FOCUS = 'mDisplayId=0 mCurrentFocus=Window{aaa u0 com.android.launcher3/.uioverrides.QuickstepLauncher}'


class Tests(unittest.TestCase):
    def test_adb_absolute_path_or_explicit_only(self):
        folder = Path(__file__).resolve().parent
        executable = folder / ('adb.exe' if os.name == 'nt' else 'adb')
        with patch.dict(os.environ, {'PATH': os.pathsep.join(['', '.', 'relative'])}), \
                patch.object(Path, 'is_file', return_value=True), \
                patch('frames.os.access', return_value=True):
            self.assertRaises(f.Invalid, f.find_adb)
            self.assertRaises(f.Invalid, f.find_adb, folder / 'adb.cmd')
            self.assertEqual(f.find_adb(executable), str(executable))
            os.environ['PATH'] = str(folder)
            self.assertEqual(f.find_adb(), str(executable))

    def test_local_usb_environment(self):
        overrides = {name: 'mock' for name in (
            'ANDROID_SERIAL', 'ADB_SERVER_SOCKET', 'ANDROID_ADB_SERVER_ADDRESS',
            'ANDROID_ADB_SERVER_PORT')}
        with patch.dict(os.environ, overrides), patch('frames.subprocess.Popen') as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stdout.read.return_value = b'read only\n'
            proc.wait.return_value = 0
            self.assertEqual(f.read_device('fake', 'getprop ro.product.model'), 'read only\n')
            self.assertEqual(popen.call_args.args[0], ['fake', '-d', 'shell', 'getprop ro.product.model'])
            self.assertTrue(overrides.keys().isdisjoint(popen.call_args.kwargs['env']))
            self.assertEqual(os.environ['ADB_SERVER_SOCKET'], 'mock')

    def test_invalid_historic_completion_in_full_buffer(self):
        rows = [row(1_000_000 + i*20) for i in range(120)]
        start = (1_000_000 + 95*20)*f.NS
        rows[95] = f'0,88,{start},{start-553261482398},\n'
        old = home(''.join(rows))
        fresh = row(1_003_000, 21, 1) + row(1_003_050, 32)
        new = home(''.join(rows[2:]) + fresh, total=11)
        self.assertEqual(len(old.frames), 120)
        self.assertEqual(f.home_result(old, new), (2, 32))
        self.assertRaises(f.Invalid, f.home_result, old, home(fresh, total=12))
        self.assertRaises(f.Invalid, f.home_result, old, home(fresh, total=11, pid=5))

    def test_pending_baseline_still_sets_cutoff(self):
        old = home(BEFORE + row(990, -1, 1))
        self.assertEqual(max(old.frames), 990*f.NS)
        fresh = row(1000, 21, 1) + row(1120, 32)
        for duration in (-1, 1000):
            after = home(BEFORE + row(990, duration, 1) + fresh, total=11)
            self.assertEqual(f.home_result(old, after), (2, 32))

    def test_new_bad_signal_is_rejected(self):
        for bad in (row(1210, -1), row(1210, 0), row(1210, 61_000),
                    '0,88,1210000000,9223372036854775807,\n', row(610, -4)):
            with self.subTest(bad=bad):
                self.assertRaises(f.Invalid, f.home_result, home(BEFORE),
                                  home(AFTER + bad, total=12))

    def test_old_and_duplicate_and_boundary(self):
        result = f.home_result(home(BEFORE), home(AFTER + row(1120,154) + row(1701, -1, 8), total=12))
        self.assertEqual(result, (2,154))

    def test_multiple_processes(self):
        text = fixture(package=f.QQ + ':service') + fixture(package=f.QQ, total=30, slow=3)
        self.assertEqual(f.qq_result(None, f.parse(text, f.QQ)), (30,3))
        self.assertRaises(f.Invalid, f.parse, text + text, f.QQ)

    def test_missing_or_invalid_frame(self):
        for text in ('', '0,1,2,NaN,', row(1,0), row(0), row(10,-1),
                     row(1) + row(1,10), row(10, 3, 4), '0,1,2,', row(2, 60001)):
            with self.subTest(text=text):
                self.assertRaises(f.Invalid, home, text)

    def test_stale_or_rolled(self):
        old = home(BEFORE)
        for new in [home(BEFORE),home(BEFORE,total=10),home(AFTER, total=500),
                    home(AFTER, pid=3, total=12),home(AFTER,since=2,total=12),
                    home(AFTER.replace('1,88,','0,88,'), total=11),
                    home(AFTER + row(2200,30,1), total=12),
                    home(row(1500,30,1)+row(2400),total=11)]:
            self.assertRaises(f.Invalid, f.home_result, old, new)

    def test_bad_format(self):
        for text in (fixture(BEFORE).replace('Flags','Other'),fixture(BEFORE)[:-8],
                     'X' * (f.LIMIT + 1),fixture(BEFORE)+'---PROFILEDATA---',
                     fixture(BEFORE).replace('Stats since','Wrong')):
            self.assertRaises(f.Invalid, f.parse, text, f.HOME)

    def test_histogram(self):
        self.assertEqual(f.qq_result(music(slow=1),music(total=601,slow=6)), (592,5))
        self.assertRaises(f.Invalid, f.qq_result, music(slow=2),music(total=12,slow=1))
        self.assertRaises(f.Invalid, f.qq_result, music(),music(pid=2,total=12))
        self.assertRaises(f.Invalid, f.qq_result, music(),music())
        self.assertRaises(f.Invalid, f.qq_result, None,music(total=0))
        text = fixture(package=f.QQ)
        for bad in ['NaN','8','10']:
            self.assertRaises(f.Invalid, f.parse, text.replace('5ms=9','5ms='+bad), f.QQ)

    def test_focus(self):
        f.focus(lambda _:FOCUS, f.HOME)
        for out in ('', FOCUS+'\n'+FOCUS,FOCUS.replace('u0','u1'),FOCUS.replace('Quickstep','')):
            self.assertRaises(f.Invalid, f.focus, lambda _:out, f.HOME)

    def test_secondary_display(self):
        f.focus(lambda _: 'mDisplayId=3   mCurrentFocus=null\n'+FOCUS, f.HOME)
        other = FOCUS.replace('mDisplayId=0', 'mDisplayId=3')
        for out in (other, FOCUS+'\n'+other, 'mDisplayId=0 mCurrentFocus=null\n'+other,
                    FOCUS+'\nmDisplayId=0 mCurrentFocus=null'):
            self.assertRaises(f.Invalid, f.focus, lambda _:out, f.HOME)

    def test_interactive_home_offline(self):
        data = []
        settings = 'mDisplayId=0 mCurrentFocus=Window{abc u0 com.android.settings/.Settings}'
        for n, peak in enumerate((180,120,150)):
            start = 5000 * (n+1)
            data.extend([settings, fixture(row(start-1000), total=9+3*n), settings, FOCUS,
                         fixture(row(start,30,1)+row(start+100,peak), total=11+3*n), FOCUS])
        with patch('builtins.input', return_value=''), redirect_stdout(io.StringIO()), \
                patch('frames.time.monotonic', side_effect=[0,2]*3):
            self.assertEqual(f.desktop(lambda _:data.pop(0)), 150)
        self.assertEqual(data, [])

    def test_interactive_qq_offline(self):
        activity = 'mDisplayId=0 mCurrentFocus=Window{abc u0 com.tencent.qqmusic/.activity.AppStarterActivity}'
        for initial in [['status=1'], ['2\nstatus=0', fixture(package=f.QQ, pid=2)]]:
            data = [FOCUS] + initial + [FOCUS, activity, fixture(package=f.QQ, pid=2, total=500, slow=3), activity]
            output = io.StringIO()
            with patch('builtins.input', return_value=''), redirect_stdout(output), patch('frames.time.sleep'):
                f.qq(lambda _:data.pop(0))
            self.assertIn('≥1 秒档 3 帧', output.getvalue())
            self.assertNotIn('mCurrentFocus', output.getvalue())
            self.assertEqual(data, [])


if __name__ == '__main__':
    unittest.main()
