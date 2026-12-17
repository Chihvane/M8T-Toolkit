"""Synthetic, offline tests of the layer and HWUI cross-check."""
import contextlib
import dataclasses
import io
import unittest
from unittest.mock import patch

import app_window
from frames import Invalid
import present as p

PKG = "com.android.settings"
ACT = PKG + ".Settings"
DEV = "Shanling M8T\nShanling_M8T\n33\n1.76\n0\n"
FOCUS = "mDisplayId=0 mCurrentFocus=Window{abc u0 " + PKG + "/.Settings}"
PERIOD = 16_666_666
BASE = 10_000_000_000


def times(n):
    return [BASE + PERIOD * (i + (i > 12)) for i in range(n)]


def layer(n=50):
    return "id 125\n16666666\n0 0 0\n" + "".join(
        f"{x-1}\t{x}\t{x-2}\n" for x in times(n))


def frames(n=50):
    top = (f"** Graphics info for pid 42 [{PKG}] **\nPipeline=Skia (OpenGL)\n"
           f"Window: {PKG}/{ACT}\nStats since: 200ns\n---PROFILEDATA---\n"
           + ",".join(p.COLUMNS) + ",\n")
    rows = []
    for i, t in enumerate(times(n)):
        due = p.SENTINEL if i == 4 else t - (29 if i == 8 else 8)*p.NS
        rows.append(f"0,{t-32*p.NS},{t-12*p.NS},{due},{t},\n")
    return top + "".join(rows) + "---PROFILEDATA---\n"


class Present(unittest.TestCase):
    def setUp(self):
        self.old = p.layer(layer(3))
        self.new = p.layer(layer())
        self.pre = p.window(frames(3), PKG)
        self.post = p.window(frames(), PKG)

    def test_counts(self):
        r = p.stats(self.pre, self.post, self.old, self.new)
        self.assertEqual((r["intervals"], r["new"], r["over25"]), (40, 47, 1))
        self.assertEqual((r["present_ms"], r["draw_ms"], r["largest_ms"]), (32, 20, 33.333))
        self.assertEqual((r["known"], r["late"]), (40, 1))
        self.assertEqual((r["spaced"], r["first_late"]), (1, False))

    def test_present_gap_with_even_starts(self):
        # A display gap does not imply a gap between scheduled starts.
        rows = [list(r) for r in self.post.rows]
        for j in range(13, len(rows)):
            rows[j][1] -= PERIOD
        rows[3][3] = p.SENTINEL
        r = p.stats(self.pre,dataclasses.replace(self.post,rows=rows),self.old,self.new)
        self.assertEqual((r["spaced"], r["first_late"], r["over25"]), (0, None, 1))

    def test_layer_changes(self):
        for alt in [dict(number=9), dict(period=16_666_667), dict(times=tuple(times(25))),
                    dict(times=self.new.times[1:2] + self.new.times[3:]),
                    dict(times=(1, 2) + self.new.times[2:])]:
            with self.assertRaises(Invalid):
                p.stats(self.pre, self.post, self.old, dataclasses.replace(self.new, **alt))

    def test_multiple_windows_and_missing_columns(self):
        for text in (frames()+frames(), frames().replace("IntendedVsync", "Other"),
                     frames().replace("Window: ", "Window: Dialog "),
                     frames().replace("42 [", "42 [wrong.")):
            with self.assertRaises(Invalid):
                p.window(text, PKG)

    def test_duplicate_and_invalid_fences(self):
        for text in (layer()+layer(), layer()[3:], "id 8\n16666666\n0 0 0\n", layer().replace("16666666\n","8000000\n"),
                     layer()+f"1 {times(50)[-1]} 2\n", "id 8\n16666666\n1 9223372036854775807 2\n"):
            with self.assertRaises(Invalid):
                p.layer(text)

    def test_wrong_frame_or_surface(self):
        for data in (dict(pid=64), dict(activity="elsewhere"), dict(pipeline="Vulkan"), dict(epoch=95)):
            with self.assertRaises(Invalid):
                p.stats(self.pre,dataclasses.replace(self.post, **data),self.old,self.new)
        for idx,value in [(0,1), (1,0), (2,0), (2,times(9)[7]+1), (3,0), (4,0), (4,p.SENTINEL)]:
            rows = [list(r) for r in self.post.rows]
            rows[7][idx] = value
            with self.assertRaises(Invalid):
                p.stats(self.pre,dataclasses.replace(self.post,rows=rows),self.old,self.new)

    def test_midstream_hole(self):
        for missing in (0, p.SENTINEL):
            hole = layer().replace(f"\t{times(10)[9]}\t", f"\t{missing}\t")
            with self.assertRaises(Invalid):
                p.layer(hole)
        self.assertEqual(p.layer(layer()+"1 9223372036854775807 2\n"), self.new)

    def test_no_new_draw_or_app_hole(self):
        with self.assertRaises(Invalid):
            p.stats(self.post,self.post,self.old,self.new)
        rows = self.post.rows[:11] + ((0,0,0,0,0),) + self.post.rows[11:]
        with self.assertRaises(Invalid):
            p.stats(self.pre,dataclasses.replace(self.post,rows=rows),self.old,self.new)

    def test_command_input(self):
        for bad in ("abc;echo", "a'b", "x\ny", "`x`", "x|y", "$(x)", "x\\y"):
            with self.assertRaises(Invalid):
                p.layer_command(PKG,bad)
            with self.assertRaises(Invalid):
                p.layer_command(bad, ACT)
        self.assertIn('latency "$n"',p.layer_command(PKG,ACT + "$Inner"))
        with self.assertRaises(Invalid):
            app_window.run(lambda cmd: self.fail(cmd), "unlisted", scroll=True)

    def flow(self, dynamic=False, cpu=False):
        g = iter([frames(3),frames()])
        f = iter([layer(3),layer(4 if dynamic else 3),layer()])
        def read(cmd):
            if cmd.startswith("getprop "):
                return DEV
            if cmd.startswith("dumpsys window displays"):
                return FOCUS
            if cmd == p.layer_command(PKG,ACT):
                return next(f)
            if cmd == "dumpsys gfxinfo "+PKG+" framestats":
                return next(g)
            self.fail(cmd)
        output = io.StringIO()
        with patch("builtins.input",return_value=""),patch("present.time.sleep"), \
                contextlib.redirect_stdout(output):
            app_window.run(read, PKG, scroll=True, cpu=cpu)
        return output.getvalue()

    def test_opt_in(self):
        output = self.flow()
        self.assertIn("1/40",output)
        self.assertNotIn(ACT,output)
        self.assertNotIn(str(BASE),output)

    def test_cpu_optional(self):
        with patch('cluster.sample', side_effect=[1, 2]) as get, \
                patch('cluster.summary', return_value='cpu summary') as describe:
            self.assertNotIn('cpu summary', self.flow())
            get.assert_not_called()
            result = self.flow(cpu=True)
            self.assertIn('cpu summary', result)
            self.assertIn('1/40', result)
            self.assertEqual([c.args[1:] for c in get.call_args_list], [(PKG, 42)] * 2)
            describe.assert_called_once_with(1, 2)

    def test_cpu_error_keeps_frame_data(self):
        for effects in ([Invalid('hidden')], [1, OSError('hidden')]):
            with patch('cluster.sample', side_effect=effects):
                result = self.flow(cpu=True)
                self.assertIn('计数不可用', result)
                self.assertNotIn('hidden', result)
                self.assertIn('1/40', result)

    def test_cpu_requires_scroll(self):
        with self.assertRaises(Invalid):
            app_window.run(lambda cmd: self.fail(cmd), PKG, cpu=True)

    def test_moving_background(self):
        with self.assertRaises(Invalid):
            self.flow(True)


if __name__ == "__main__":
    unittest.main()
