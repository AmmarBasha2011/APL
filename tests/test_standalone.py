"""A program packed into a copy of the APL executable (no PyInstaller needed)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import standalone  # noqa: E402


class Standalone(unittest.TestCase):

    def test_embedded_program_configures_the_console_first(self):
        """A packed program prints Arabic on Windows: the console must be set up
        before the program runs, not by the CLI it never reaches."""
        import core.cli as cli
        from core import standalone as mod
        calls = []
        original_console, original_payload = cli._configure_console, mod.embedded_program
        cli._configure_console = lambda: calls.append("console")
        mod.embedded_program = lambda: {"name": "a.apl", "source": 'اطبع 1\n'}
        try:
            self.assertEqual(mod.run_embedded(), 0)
        finally:
            cli._configure_console = original_console
            mod.embedded_program = original_payload
        self.assertEqual(calls, ["console"])

    def test_pack_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "fake"
            exe.write_bytes(b"BINARY" * 100)
            out = standalone.pack(exe, 'اطبع("مرحبا")\n', "a.apl", Path(d) / "out")
            self.assertTrue(out.read_bytes().startswith(b"BINARY" * 100))
            self.assertEqual(standalone.read_payload(out), {"name": "a.apl", "source": 'اطبع("مرحبا")\n'})
            self.assertIsNone(standalone.read_payload(exe))

    def test_plain_apl_has_no_payload(self):
        self.assertIsNone(standalone.embedded_program())

    def test_garbage_tail_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x"
            f.write_bytes(b"\xff" * 5 + standalone.MAGIC)
            self.assertIsNone(standalone.read_payload(f))

    def test_installed_build_without_frozen_says_what_is_needed(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.apl").write_text('اطبع("x")\n', encoding="utf-8")
            from core import cli
            self.assertNotEqual(cli._build_installed([str(Path(d) / "a.apl")]), 0)


if __name__ == "__main__":
    unittest.main()
