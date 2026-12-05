"""Every starter project (`عمار مشروع جديد --نوع ...`) is created, its tests pass, and its programs run."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import starters  # noqa: E402

APL = [sys.executable, str(ROOT / "apl.py")]


def apl(args, cwd, stdin=None):
    env = dict(os.environ, APL_HOME=str(cwd / ".home"), HOME=str(cwd / ".home"), USERPROFILE=str(cwd / ".home"))
    return subprocess.run(APL + args, cwd=cwd, capture_output=True, text=True, env=env, input=stdin, timeout=120)


class Starters(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def make(self, kind):
        done = apl(["مشروع", "جديد", "p", "--نوع", kind], self.root)
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.root / "p"

    def test_each_kind_tests_pass(self):
        for kind in ("web", "game", "bot", "cli", "data"):
            with self.subTest(kind):
                folder = self.make(kind) if kind == "web" else None
                if folder is None:
                    sub = self.root / kind
                    sub.mkdir()
                    done = apl(["مشروع", "جديد", "p", "--نوع", kind], sub)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    folder = sub / "p"
                result = apl(["اختبار"], folder)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("0 فشل", result.stdout)

    def test_libs_flag_records_libraries_and_survives_failed_install(self):
        done = apl(["مشروع", "جديد", "p", "--مكتبات", "zz-no-such-lib"], self.root)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        readme = (self.root / "p" / "README.md").read_text(encoding="utf-8")
        self.assertIn("عمار ثبت zz-no-such-lib", readme)
        self.assertTrue((self.root / "p" / "main.apl").is_file())

    def test_libs_flag_needs_a_name(self):
        done = apl(["مشروع", "جديد", "p", "--مكتبات"], self.root)
        self.assertNotEqual(done.returncode, 0)
        self.assertFalse((self.root / "p").exists())

    def test_programs_run(self):
        for kind, args, stdin, expect in (
                ("game", ["--آلي"], None, "محاولات"),
                ("bot", [], "مرحبا\nخروج\n", "أهلاً"),
                ("data", [], None, "الإجمالي"),
                ("cli", ["أضف", "مهمة"], None, "اتضافت"),
        ):
            with self.subTest(kind):
                sub = self.root / ("r" + kind)
                sub.mkdir()
                apl(["مشروع", "جديد", "p", "--نوع", kind], sub)
                result = apl(["شغل", "main.apl", *args], sub / "p", stdin)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(expect, result.stdout)

    def test_cli_list_and_done(self):
        apl(["مشروع", "جديد", "p", "--نوع", "cli"], self.root)
        folder = self.root / "p"
        apl(["شغل", "main.apl", "أضف", "خبز"], folder)
        self.assertIn("[ ] 1 خبز", apl(["شغل", "main.apl", "قائمة"], folder).stdout)
        apl(["شغل", "main.apl", "أنجز", "1"], folder)
        self.assertIn("[x] 1 خبز", apl(["شغل", "main.apl", "قائمة"], folder).stdout)
        self.assertNotEqual(apl(["شغل", "main.apl", "أنجز", "99"], folder).returncode, 0)

    def test_unknown_kind_and_aliases(self):
        bad = apl(["مشروع", "جديد", "p", "--نوع", "غريب"], self.root)
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(starters.kind_of("بوت"), "bot")
        self.assertEqual(starters.kind_of("WEB"), "web")

    def test_default_project_unchanged(self):
        done = apl(["مشروع", "جديد", "q"], self.root)
        self.assertEqual(done.returncode, 0)
        self.assertTrue((self.root / "q" / "اختبار_رئيسي.apl").is_file())


if __name__ == "__main__":
    unittest.main()
