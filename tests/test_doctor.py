"""The doctor's new checks: project, library word clashes, last crash, version."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import repair  # noqa: E402


class Doctor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = Path.cwd()
        self.home = os.environ.get("APL_HOME")
        os.environ["APL_HOME"] = self.tmp.name
        self.addCleanup(self.restore)

    def restore(self):
        os.chdir(self.old)
        if self.home is None:
            os.environ.pop("APL_HOME", None)
        else:
            os.environ["APL_HOME"] = self.home

    def test_core_words_and_owners(self):
        self.assertIn("طول", repair.core_words())
        vocab = {"a": {"x", "y"}, "b": {"y", "طول"}}
        owners = repair.word_owners([{"name": "a"}, {"name": "b"}], lambda e: vocab[e["name"]])
        self.assertEqual(sorted(owners["y"]), ["a", "b"])
        self.assertEqual(owners["x"], ["a"])

    def test_no_project(self):
        os.chdir(self.tmp.name)
        self.assertEqual(repair._project().status, "ok")

    def test_project_missing_entry_and_library(self):
        folder = Path(self.tmp.name) / "p"
        folder.mkdir()
        (folder / "apl.toml").write_text('name = "p"\nentry = "main.apl"\nlibraries = ["لا_توجد_مكتبة"]\n', encoding="utf-8")
        os.chdir(folder)
        check = repair._project()
        self.assertEqual(check.status, "warn")
        self.assertIn("main.apl", check.message)
        self.assertIn("لا_توجد_مكتبة", check.message)

    def test_project_ok(self):
        folder = Path(self.tmp.name) / "p"
        folder.mkdir()
        (folder / "apl.toml").write_text('name = "p"\nentry = "main.apl"\nlibraries = []\n', encoding="utf-8")
        (folder / "main.apl").write_text("اطبع(1)\n", encoding="utf-8")
        os.chdir(folder)
        self.assertEqual(repair._project().status, "ok")

    def test_last_crash_has_a_fix(self):
        from core import crash
        self.assertEqual(repair._last_crash().status, "ok")
        crash.record(ValueError("x"))
        check = repair._last_crash()
        self.assertEqual(check.status, "warn")
        check.fix()
        self.assertIsNone(crash.load())

    def test_all_checks_run_and_cli(self):
        keys = {c.key for c in repair.run_checks()}
        self.assertTrue({"version", "clashes", "project", "crash"} <= keys)
        self.assertEqual(repair.main(["--cli"]) in (0, 1), True)


if __name__ == "__main__":
    unittest.main()
