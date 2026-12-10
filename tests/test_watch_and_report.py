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
sys.path.insert(0, str(ROOT / "tests"))

from core import crash, watch  # noqa: E402
from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()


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

    def test_the_program_variables_are_recorded(self):
        rows = crash.snapshot({"س": 7, "قايمة": [1, 2], "_داخلي": object(),
                               "mod": sys, "دالة": len})
        self.assertEqual([row["name"] for row in rows], ["س", "قايمة"])
        self.assertEqual(rows[0]["type"], "int")

    def test_state_text_lists_the_variables(self):
        data = {"vars": [{"name": "س", "type": "int", "text": "7"},
                         {"name": "اسم", "type": "str", "text": "'عمار'"}]}
        text = crash.state_text(data)
        self.assertIn("س", text)
        self.assertIn("'عمار'", text)
        self.assertIn("مفيش متغيرات", crash.state_text({}))

    def test_restore_brings_back_literals_only(self):
        data = {"vars": [{"name": "س", "type": "int", "text": "7"},
                         {"name": "قايمة", "type": "list", "text": "[1, 2]"},
                         {"name": "كائن", "type": "X", "text": "<X object at 0x1>"}]}
        values, shown = crash.restore(data)
        self.assertEqual(values, {"س": 7, "قايمة": [1, 2]})
        self.assertEqual([row["name"] for row in shown], ["كائن"])

    def test_dissect_opens_a_session_on_the_last_state(self):
        with tempfile.TemporaryDirectory() as d:
            prog = Path(d) / "boom.apl"
            prog.write_text("المتغير س = 7\nالمتغير اسم = \"عمار\"\nاطبع(1 / 0)\n", encoding="utf-8")
            env = {**os.environ, "APL_HOME": self.tmp.name, "PYTHONIOENCODING": "utf-8"}
            subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(prog)],
                           capture_output=True, text=True, env=env, timeout=120)
            result = subprocess.run([sys.executable, str(ROOT / "apl.py"), "افحص-العطل"],
                                    input="اطبع(س + 1)\nاطبع(اسم)\nخروج\n", capture_output=True,
                                    text=True, encoding="utf-8", env=env, timeout=120)
            out = clean_text(result.stdout)
            self.assertEqual(result.returncode, 0, out + result.stderr)
            self.assertIn("ZeroDivisionError", out)
            self.assertIn("8", out)
            self.assertIn("عمار", out)

    def test_dissect_without_a_crash_is_an_error(self):
        result = subprocess.run([sys.executable, str(ROOT / "apl.py"), "افحص-العطل"],
                                capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "APL_HOME": self.tmp.name}, timeout=120)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("مفيش عطل", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
