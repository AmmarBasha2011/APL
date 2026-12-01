"""The Studio editor's right-to-left mark is a display aid and never leaves the editor."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.apps import studio  # noqa: E402


class EditorMarks(unittest.TestCase):
    def test_mark_only_on_arabic_lines(self):
        shown = studio.mark_lines('# hello\nاطبع "x"\n\nx = 1')
        lines = shown.split("\n")
        self.assertFalse(lines[0].startswith(studio.RLM))
        self.assertTrue(lines[1].startswith(studio.RLM))
        self.assertFalse(lines[3].startswith(studio.RLM))

    def test_round_trip_is_exact(self):
        source = '# اكتب كودك هنا واضغط F5\nاطبع "أهلاً بالعالم"\nx = 1\n'
        self.assertEqual(studio.strip_marks(studio.mark_lines(source)), source)

    def test_marking_twice_adds_one_mark(self):
        once = studio.mark_lines('اطبع "x"')
        self.assertEqual(studio.mark_lines(once), once)
        self.assertEqual(once.count(studio.RLM), 1)

    def test_switch_off(self):
        os.environ["APL_EDITOR_RTL"] = "0"
        try:
            self.assertFalse(studio.rtl_enabled())
        finally:
            del os.environ["APL_EDITOR_RTL"]
        self.assertTrue(studio.rtl_enabled())

    def test_marked_code_still_runs_if_it_leaks(self):
        # Safety net: stripping is applied before running, and the stripped text compiles.
        from core.runner.execution import Compilation
        Compilation(studio.strip_marks(studio.mark_lines('اطبع("مرحبا")\n')), "t.apl")


try:
    import tkinter  # noqa: F401
except ImportError:
    tkinter = None


@unittest.skipIf(tkinter is None or not (os.environ.get("DISPLAY") or sys.platform in ("win32", "darwin")),
                 "needs tkinter and a display")
class EditorWidget(unittest.TestCase):
    def test_get_never_returns_marks(self):
        root = tkinter.Tk()
        try:
            frame, text = studio.make_editor(root)
            text.insert("1.0", 'اطبع "x"\nx = 1\n')
            text.paint()
            self.assertIn(studio.RLM, tkinter.Text.get(text, "1.0", "end"))
            self.assertNotIn(studio.RLM, text.get("1.0", "end"))
            self.assertEqual(text.get("1.0", "end-1c"), 'اطبع "x"\nx = 1\n')
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()


class CodeLines(unittest.TestCase):
    def test_ar_code_keeps_logical_order(self):
        from core.apps import gui
        gui.STATE["visual"] = False
        line = 'اطبع(احسب(6, 3, "+"))'
        shown = gui.ar_code(line)
        self.assertEqual(shown, gui.LRM + line)
        self.assertEqual(gui.ar_code("x = 1"), "x = 1")
        self.assertEqual(shown.replace(gui.LRM, ""), line)

    def test_ltr_option(self):
        os.environ["APL_EDITOR_RTL"] = "ltr"
        try:
            self.assertTrue(studio.mark_lines("اطبع(1)").startswith(studio.LRM))
            self.assertEqual(studio.strip_marks(studio.mark_lines("اطبع(1)")), "اطبع(1)")
        finally:
            del os.environ["APL_EDITOR_RTL"]
