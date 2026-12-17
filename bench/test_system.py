"""Private-data-free tests for the platform reporting and observation paths."""
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

import app_window as win
import cache_window as cache
import system_report as sr
from frames import Invalid

PKG="com.apple.android.music"
DEVICE="Shanling M8T\nShanling_M8T\n33\n1.76\n0\n"


def record(start=1,end=5,pkg=PKG):
    return f"""Package: {pkg}
Version: 12
Stats since: {start}ns
Stats end: {end}ns
Total frames rendered: 12
Janky frames: 4 (33.33%)
90th percentile: 40ms
99th percentile: 1000ms
Number Slow UI thread: 2
HISTOGRAM: 5ms=9 950ms=1 1000ms=1 4950ms=1
GPU HISTOGRAM: 5ms=12
"""


def vm(t):
    return (f"{1700000000000+t*1000}\n{100+t}.00 44.00\n"
            + "".join(f"{k}\nsome avg10=0.0 total={t*5000}\n" for k in ("cpu","memory","io"))
            + f"pswpin {t}\npswpout 0\npgmajfault 10\nThermal Status: 0\n")


def data(count=12):
    return (f"** Graphics info for pid 33 [{PKG}] **\nStats since: 123ns\n"
            f"Total frames rendered: {count}\nHISTOGRAM: 5ms={count-3} 950ms=1 1000ms=2 4950ms=0\n")


class Tests(unittest.TestCase):
    def test_cache_observer(self):
        raw="1234.60 34.32\n561 10078\n9080 210\n1050000000 10 12\n16 (CACHED_ACTIVITY)\nfrozen 0\n  mWakefulness=Asleep\n9080"
        a=cache.parse(raw)
        frozen=raw.replace("1234.60","1249.60").replace("frozen 0","frozen 1")
        b=cache.parse(frozen)
        self.assertEqual(cache.delta(a,b,100),(0.0,0.0))
        self.assertEqual(cache.delta(a,cache.parse(frozen.replace(" 210"," 510")),100),(20.0,0.0))
        self.assertRaises(Invalid,cache.parse,raw[:-1])
        self.assertRaises(Invalid,cache.delta,a,cache.parse(frozen.replace("561","500")),100)
        self.assertRaises(Invalid,cache.run,None,"com.android.settings",165)
        out=StringIO()
        inputs=[DEVICE+"100\n",raw,frozen]
        with patch('cache_window.time.sleep'),redirect_stdout(out):
            cache.run(lambda _:inputs.pop(0),PKG,15)
        self.assertIn("0→1",out.getvalue())
        self.assertNotIn("10078",out.getvalue())

    def test_valid(self):
        report=sr.history(record()+record(5,10)+record(pkg="ignored.package"))
        self.assertEqual(len(report[PKG]),2)
        self.assertEqual(report[PKG][0]["bins_ge_1000"],2)
        self.assertNotIn("ignored.package",sr.render(report))

    def test_incomplete(self):
        for s in [record().replace('5ms=9','5ms=7'), record(7,2), record()+record(),
                  record().replace('5ms=9','5ms=9 5ms=0'),record().replace('4 (','44 (')]:
            self.assertIsNone(sr.history(s)[PKG])
        self.assertEqual(sr.history(record().replace('rendered: 12','rendered: 0'))[PKG],[])
        self.assertRaises(Invalid,sr.history,'')

    def test_gate(self):
        seen=[]
        def read(s):
            seen.append(s)
            return DEVICE.replace("1.76","1.75")
        self.assertRaises(Invalid,sr.report,read)
        self.assertEqual(len(seen),1)
        self.assertRaises(Invalid,win.run,read,"random.package")

    def test_psi(self):
        before=win.counters(vm(1))
        after=win.counters(vm(21))
        result=win.compare(before,after,"")
        self.assertEqual(result['pressure_some_pct']['cpu'],0.5)
        self.assertEqual(result['vm_delta']['pswpin'],20)
        self.assertRaises(Invalid,win.compare,after,before,"")
        self.assertRaises(Invalid,win.compare,before,dict(after,epoch=1),"")
        self.assertRaises(Invalid,win.counters,vm(1).replace("cpu","io"))

    def test_hal(self):
        rows=["1700000001.000  11  33 E ANDR-PERF-RESOURCEQS: AddAndApply() 167: Failed to apply optimization [2, 0]",
              "1700000001.400  11  33 E ANDR-PERF-RESOURCEQS: ANDR-PERF-RESOURCEQS: RemoveAndApply() 292: Failed to reset optimization here [2, 0]"]
        self.assertEqual(win.resource_errors("\n".join(rows),1700000001000,1700000001400),
                         {"AddAndApply[2,0]":1})
        self.assertEqual(win.resource_errors(rows[1],1700000001200,1700000001401),
                         {"RemoveAndApply[2,0]":1})
        self.assertFalse(win.resource_errors("unrelated",0,9999999999999))

    def test_launch_pattern(self):
        seq="30 21 21 20 20 60 30 361 12 30 21 21 20 20 21 21 20 20".split()
        req=[(i*2, 'AddAndApply['+x[0]+','+x[1:]+']') for i,x in enumerate(seq)]
        reset=[(435,'RemoveAndApply[2,'+k+']') for k in '0011']
        self.assertEqual(win.launch_pattern(req+reset),[dict(request_span_ms=34,reset_after_ms=401)])
        self.assertIsNone(win.launch_pattern(req)[0]['reset_after_ms'])
        self.assertFalse(win.launch_pattern(req[:-1]+reset))
        self.assertFalse(win.launch_pattern(req[:5]+req[6:7]+req[5:6]+req[7:]))
        self.assertFalse(win.launch_pattern(req[:-1]+[(51,req[-1][1])]))
        self.assertIsNone(win.launch_pattern(req+[(900,k) for _,k in reset])[0]['reset_after_ms'])

    def test_histogram(self):
        a,b=win.parse(data(12),PKG),win.parse(data(31),PKG)
        self.assertEqual(win.histogram(a,b)['frames'],19)
        self.assertEqual(win.histogram(None,b)['bins_ge_1000'],2)
        self.assertRaises(Invalid,win.histogram,b,a)
        b.pid=50
        self.assertRaises(Invalid,win.histogram,a,b)

    def test_mock_flow(self):
        f="mDisplayId=0 mCurrentFocus=Window{abc u0 "
        home=f+"com.android.launcher3/.QuickstepLauncher}"
        app=f+PKG+"/.MainActivity}"
        responses=[DEVICE,home,"33\nstatus=0",data(),home,vm(1),app,vm(21),app,data(40),app,""]
        output=StringIO()
        with patch('builtins.input',return_value=''),patch('app_window.time.sleep'),redirect_stdout(output):
            win.run(lambda _:responses.pop(0),PKG)
        self.assertFalse(responses)
        self.assertIn("'frames': 28",output.getvalue())
        self.assertNotIn("MainActivity",output.getvalue())

    def test_missing_focus_and_slow_sample(self):
        f="mDisplayId=0 mCurrentFocus=Window{abc u0 "
        home=f+"com.android.launcher3/.QuickstepLauncher}"
        app=f+PKG+"/.MainActivity}"
        for sequence in [[home],[app,vm(28),app,data(),app,""],[app,vm(21),home]]:
            responses=[DEVICE,home,"status=1",home,vm(1),*sequence]
            output=StringIO()
            with patch('builtins.input',return_value=''),patch('app_window.time.sleep'),redirect_stdout(output):
                self.assertRaises(Invalid,win.run,lambda _:responses.pop(0),PKG)
            self.assertFalse(responses)
            self.assertNotIn("系统指标",output.getvalue())


if __name__=="__main__":
    unittest.main()
