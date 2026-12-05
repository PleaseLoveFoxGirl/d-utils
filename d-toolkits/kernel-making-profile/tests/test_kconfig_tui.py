"""Unit and CLI tests for kconfig_tui.py."""

import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("kconfig_tui", ROOT / "kconfig_tui.py")
kconfig = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = kconfig
SPEC.loader.exec_module(kconfig)


SAMPLE = """#
# test configuration
#
CONFIG_INET=y
# CONFIG_PRINTK is not set
# CONFIG_PRINTK_TIME is not set
# CONFIG_EARLY_PRINTK is not set
# CONFIG_DYNAMIC_DEBUG is not set
# CONFIG_IPV6 is not set
# CONFIG_IPV6_MULTIPLE_TABLES is not set
# CONFIG_IPV6_MROUTE is not set
CONFIG_CONSOLE_LOGLEVEL_DEFAULT=7
CONFIG_CC_VERSION_TEXT=\"gcc\"
# CONFIG_LTO_NONE is not set
CONFIG_LTO_CLANG_THIN=y
# CONFIG_LTO_CLANG_FULL is not set
CONFIG_CFI_CLANG=y
"""


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = kconfig.KernelConfig(SAMPLE.splitlines())

    def test_round_trip_preserves_unmanaged_lines(self):
        self.assertEqual("\n".join(self.config.lines) + "\n", SAMPLE)

    def test_toggle_and_typed_values(self):
        self.config.set("PRINTK", "y")
        self.config.set("CONFIG_CONSOLE_LOGLEVEL_DEFAULT", "9")
        self.config.set("CONFIG_CC_VERSION_TEXT", "clang")
        self.assertIn("CONFIG_PRINTK=y", self.config.lines)
        self.assertIn("CONFIG_CONSOLE_LOGLEVEL_DEFAULT=9", self.config.lines)
        self.assertIn('CONFIG_CC_VERSION_TEXT="clang"', self.config.lines)
        self.assertEqual(len(self.config.changes()), 3)

    def test_unknown_symbol_requires_explicit_permission(self):
        with self.assertRaises(kconfig.ConfigError):
            self.config.set("CONFIG_TYPO", "y")
        self.config.set("CONFIG_TYPO", "y", allow_new=True)
        self.assertEqual(self.config.get("CONFIG_TYPO"), "y")
        self.config.reset()
        self.assertNotIn("CONFIG_TYPO", self.config.options)
        self.assertEqual("\n".join(self.config.lines) + "\n", SAMPLE)

    def test_profile_and_dependency_check(self):
        self.config.apply_profile("diagnostics")
        self.assertEqual(self.config.get("CONFIG_PRINTK"), "y")
        self.assertFalse(any(issue.severity == "error" for issue in self.config.validate()))
        self.config.set("CONFIG_LTO_CLANG_FULL", "y")
        self.assertTrue(any(issue.severity == "error" for issue in self.config.validate()))

    def test_atomic_save_creates_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "generated.config"
            output.write_text("old\n", encoding="utf-8")
            self.config.set("CONFIG_PRINTK", "y")
            backup = self.config.save(output)
            self.assertEqual(backup.read_text(encoding="utf-8"), "old\n")
            self.assertIn("CONFIG_PRINTK=y", output.read_text(encoding="utf-8"))
            self.assertEqual(self.config.changes(), [])

    def test_batch_cli_generates_without_touching_input(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / ".config"
            output = Path(directory) / "out.config"
            source.write_text(SAMPLE, encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = kconfig.main([
                    "-i", str(source), "-o", str(output),
                    "--profile", "diagnostics,ipv6", "--set", "CONFIG_CONSOLE_LOGLEVEL_DEFAULT=9",
                ])
            self.assertEqual(result, 0)
            self.assertEqual(source.read_text(encoding="utf-8"), SAMPLE)
            generated = output.read_text(encoding="utf-8")
            self.assertIn("CONFIG_IPV6=y", generated)
            self.assertIn("CONFIG_PRINTK=y", generated)
            self.assertIn("CONFIG_CONSOLE_LOGLEVEL_DEFAULT=9", generated)
            self.assertIn("修改 8 项", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
