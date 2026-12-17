"""Offline tests with small synthetic inputs, no firmware or device required."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import verify


ROOT = Path(__file__).resolve().parent


class Verification(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(work.cleanup)
        self.file = Path(work.name) / "M8T V1.76 [测试].ZIP"

    def test_matching_content_and_read_only(self):
        content = b"sample bytes for testing only"
        self.file.write_bytes(content)
        old = self.file.stat().st_mtime_ns
        with patch.multiple(verify, SIZE=len(content), BLOCK=3, SHA256=hashlib.sha256(content).hexdigest()):
            self.assertEqual(verify.verify(self.file)[0], 0)
        self.assertEqual(old, self.file.stat().st_mtime_ns)
        self.assertEqual(self.file.read_bytes(), content)
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_same_length_mismatch(self):
        self.file.write_bytes(b"abc")
        with patch.multiple(verify, SIZE=3, SHA256=hashlib.sha256(b"abd").hexdigest()):
            status, message = verify.verify(self.file)
        self.assertEqual(status, 1)
        self.assertIn(hashlib.sha256(b"abc").hexdigest(), message)

    def test_incomplete(self):
        self.file.write_bytes(b"short")
        with patch("verify.hashlib.sha256") as sha:
            self.assertEqual(verify.verify(self.file)[0], 1)
            sha.assert_not_called()

    def test_changed_during_read(self):
        self.file.write_bytes(b"abc")
        with patch.multiple(verify, SIZE=3, SHA256=hashlib.sha256(b"abc").hexdigest()), \
                patch("verify.os.path.samestat", return_value=False):
            self.assertEqual(verify.verify(self.file)[0], 2)

    def test_wrong_file(self):
        for name in ("M8T-Toolkit-1.1.0.zip", "tool.apk", "missing.zip", "folder.zip"):
            path = self.file.parent / name
            if name == "folder.zip":
                path.mkdir()
            elif name != "missing.zip":
                path.write_bytes(b"sample")
            code, message = verify.verify(path)
            self.assertEqual(code, 2)
            self.assertNotIn(str(path), message)

    def test_reference_agrees_with_powershell(self):
        text = (ROOT.parent / "Verify-M8T.ps1").read_text(encoding="ascii")
        self.assertIn(f"$ExpectedBytes = [long]{verify.SIZE}\n", text)
        self.assertIn(f"$ExpectedHash = '{verify.SHA256}'\n", text)


if __name__ == "__main__":
    unittest.main()
