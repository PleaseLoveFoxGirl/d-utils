"""Tests for supers.py package parsing and command construction."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("supers", ROOT / "supers.py")
supers = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = supers
SPEC.loader.exec_module(supers)


class SearchTests(unittest.TestCase):
    def test_filter_is_applied_in_python_not_a_shell(self):
        result = subprocess.CompletedProcess(
            ["apt-cache"], 0,
            "ripgrep - fast search\nvim - editor\npython-ripgrep - bindings\n",
            "",
        )
        with patch.object(supers.subprocess, "run", return_value=result) as run:
            packages = supers.search_packages("grep", "python")
        self.assertEqual([package.name for package in packages], ["python-ripgrep"])
        self.assertEqual(run.call_args.args[0], ["apt-cache", "search", "grep"])
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_optional_filter_and_limit_are_not_required(self):
        result = subprocess.CompletedProcess(["apt-cache"], 0, "vim - editor\n", "")
        with patch.object(supers.subprocess, "run", return_value=result):
            self.assertEqual(supers.main(["vim"]), 0)

    def test_empty_keyword_is_rejected_before_running_apt(self):
        with patch.object(supers.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                supers.search_packages("  ")
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
