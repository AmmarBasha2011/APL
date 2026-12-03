"""REPL completion: library words, Arabic methods after a dot, and the help line."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.runner import interactive  # noqa: E402


class Completion(unittest.TestCase):
    def test_keywords_and_session_names(self):
        self.assertIn("طالما", interactive.completions("ط", {}))
        self.assertIn("عدّاد", interactive.completions("عد", {"عدّاد": 1}))

    def test_arabic_methods_after_dot(self):
        found = interactive.completions("ق.أ", {})
        self.assertIn("ق.أضف", found)
        self.assertIn("ق.أزل", found)
        self.assertNotIn("ق.تقسيم", found)

    def test_english_attributes_fall_back(self):
        self.assertIsNone(interactive.completions("x.app", {}))

    def test_library_words_are_offered(self):
        interactive.library_words()
        saved = dict(interactive._LIBRARY_WORDS)
        try:
            interactive._LIBRARY_WORDS.update(words=["جدول_تجريبي"], methods=["دالة_تجريبية"])
            self.assertIn("جدول_تجريبي", interactive.completions("جدول_ت", {}))
            self.assertIn("ق.دالة_تجريبية", interactive.completions("ق.دالة", {}))
        finally:
            interactive._LIBRARY_WORDS.clear()
            interactive._LIBRARY_WORDS.update(saved)

    def test_help_line_in_a_real_session(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, APL_HOME=home)
            result = subprocess.run([sys.executable, str(ROOT / "apl.py"), "طرفية"], input="مساعدة\nاطبع(1+1)\nخروج\n",
                                    capture_output=True, text=True, env=env, timeout=60)
            self.assertIn("إكمال الكلمات", result.stdout)
            self.assertIn("2", result.stdout)


if __name__ == "__main__":
    unittest.main()
