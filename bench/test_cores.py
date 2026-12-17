"""Offline reference and fault tests for Frame Lab. No USB, APK or Android SDK required."""
import contextlib
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("core_report", Path(__file__).parent / "cores" / "verify.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class TestCores(unittest.TestCase):
    def test_reference(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            report.launches()
            report.bench("load.csv", 48)
            report.bench("light.csv", 90)
            report.bench("acceptance.csv", 48)
        for value in ("28/64", "41/64", "1/192", "0/360", "2/48"):
            self.assertIn(value, output.getvalue())

    def bad_phase(self, **data):
        runs = report.rows("load.csv")
        runs[0].update(data)
        with patch.object(report, "rows", return_value=runs), self.assertRaises(ValueError):
            report.bench("load.csv", 48)

    def test_unmatched(self):
        self.bad_phase(matched=47)

    def test_mismatched_window(self):
        self.bad_phase(window=49)
        self.bad_phase(wlate=2)

    def test_bad_timing(self):
        self.bad_phase(gaps25=0)
        self.bad_phase(frame95=1)
        self.bad_phase(queued=-1)

    def test_order(self):
        self.bad_phase(mode="B")

    def bad_launch(self, file, change):
        data = {f: report.rows(f) for f in ("launch.csv", "cores.csv")}
        change(data[file])
        with patch.object(report, "rows", side_effect=data.__getitem__), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            report.launches()

    def test_missing_sample(self):
        self.bad_launch("cores.csv", lambda samples: samples.pop(3))

    def test_invalid_control(self):
        self.bad_launch("launch.csv", lambda runs: runs[0].update(observer_ns=1))

    def test_no_transition(self):
        def disable(samples):
            for sample in samples:
                sample["active"] = 2
        self.bad_launch("cores.csv", disable)


if __name__ == "__main__":
    unittest.main()
