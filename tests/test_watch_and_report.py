"""Watch mode and crash reports."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import crash, watch  # noqa: E402


class Watch(unittest.TestCase):
    def test_reruns_when_file_changes(self):
        with tempfile.TemporaryDirectory() as d:
            prog = Path(d) / "a.apl"
            prog.write_text('اطبع(1)\n', encoding="utf-8")
            calls, said = [], []

            def fake_run(path, args):
                calls.append(1)
                return 0

            ticks = {"n": 0}

            def sleep(_):
                ticks["n"] += 1
                if ticks["n"] == 2:  # change the file while waiting
                    prog.write_text('اطبع(2)\n', encoding="utf-8")
                    os.utime(prog, ns=(10**18, 10**18))

            runs = watch.watch(prog, run=fake_run, poll=0, max_runs=2, sleep=sleep, say=said.append)
            self.assertEqual(runs, 2)
            self.assertEqual(len(calls), 2)

    def test_neighbour_apl_files_are_watched(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.apl").write_text("1", encoding="utf-8")
            (Path(d) / "b.apl").write_text("2", encoding="utf-8")
            self.assertEqual(len(watch.snapshot(Path(d) / "a.apl")), 2)

    def test_real_run_in_a_child(self):
        with tempfile.TemporaryDirectory() as d:
            prog = Path(d) / "a.apl"
            prog.write_text('اطبع("watched")\n', encoding="utf-8")
            self.assertEqual(watch.run_once(prog, []), 0)


class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["APL_HOME"] = self.tmp.name

    def tearDown(self):
        del os.environ["APL_HOME"]
        self.tmp.cleanup()

    def test_no_crash_no_report(self):
        out = []
        self.assertEqual(crash.run([], say=out.append), 1)

    def test_record_scrubs_home_and_has_no_source(self):
        try:
            raise ValueError("bad thing in %s/secret.apl" % Path.home())
        except ValueError as error:
            crash.record(error)
        data = crash.load()
        self.assertNotIn(str(Path.home()), json.dumps(data))
        self.assertIn("~", data["message"])
        self.assertIn("python", data["env"])

    def test_nothing_opens_without_yes(self):
        crash.record(ValueError("x"))
        opened = []
        crash.run([], ask=lambda _: "لا", opener=opened.append, say=lambda *_: None)
        self.assertEqual(opened, [])
        crash.run([], ask=lambda _: "ن", opener=opened.append, say=lambda *_: None)
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].startswith(crash.REPO_ISSUES))

    def test_failing_program_is_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            prog = Path(d) / "boom.apl"
            prog.write_text('اطبع(1 / 0)\n', encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(prog)],
                                    capture_output=True, text=True, env={**os.environ, "APL_HOME": self.tmp.name})
            self.assertNotEqual(result.returncode, 0)
            data = crash.load()
            self.assertTrue(data and "ZeroDivisionError" in data["type"])


if __name__ == "__main__":
    unittest.main()
