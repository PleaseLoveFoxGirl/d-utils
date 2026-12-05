"""Subprocess tests for the extensionless utility commands."""

import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class UtilityTests(unittest.TestCase):
    def test_extract_rejects_parent_directory_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escaped.txt", "must not escape")
            result = subprocess.run(
                [sys.executable, str(ROOT / "extract"), str(archive)],
                text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root.parent / "escaped.txt").exists())
            self.assertIn("拒绝", result.stderr)

    def test_extract_normal_zip_and_bigfiles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "sample.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("folder/hello.txt", "hello")
            result = subprocess.run(
                [sys.executable, str(ROOT / "extract"), str(archive)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / "sample" / "folder" / "hello.txt").read_text(), "hello")

            (root / "small.bin").write_bytes(b"x")
            (root / "large.bin").write_bytes(b"x" * 4096)
            result = subprocess.run(
                [sys.executable, str(ROOT / "bigfiles"), str(root), "-n", "1"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("large.bin", result.stdout)
            self.assertNotIn("small.bin", result.stdout)


if __name__ == "__main__":
    unittest.main()
