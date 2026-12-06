"""A member pattern that starts with a dot keeps the dot when it is replaced."""
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.libraries.registry import _apply_vocabulary  # noqa: E402


class Dot(unittest.TestCase):
    def mod(self):
        m = types.ModuleType("fake")
        m.XML_METHOD_PATTERN = r"\.(ابحث_عنصر)\("
        m.XML_METHODS = {"ابحث_عنصر": "find"}
        m.XML_PROP_PATTERN = r"\.(نص_العنصر)\b"
        m.XML_PROPS = {"نص_العنصر": "text"}
        return m

    def test_method_keeps_dot(self):
        self.assertEqual(_apply_vocabulary("ج.ابحث_عنصر(x)", self.mod(), "XML_"), "ج.find(x)")

    def test_prop_keeps_dot(self):
        self.assertEqual(_apply_vocabulary("ج.نص_العنصر", self.mod(), "XML_"), "ج.text")

    def test_pattern_without_dot_unchanged(self):
        m = types.ModuleType("f2")
        m.A_PATTERN = r"(جذر)\("
        m.A_FUNCS = {"جذر": "math.sqrt"}
        self.assertEqual(_apply_vocabulary("جذر(4)", m, "A_"), "math.sqrt(4)")


    def test_library_word_does_not_shadow_core_method(self):
        """A library spelling its own fetch as اجلب must not rewrite x.اجلب(k).

        Core gives اجلب the meaning "get" on a mapping (core/runner/patterns.py).
        A library that exports اجلب -> fetch in a dot-matching pattern used to
        win, so every dict lookup in a program with that library installed
        raised AttributeError: 'dict' object has no attribute 'fetch'.
        """
        m = types.ModuleType("fake_http")
        m.HTTP_FUNCS = {"اجلب": "fetch"}
        m.HTTP_PATTERN = r"\.?(اجلب)\s*\("
        self.assertEqual(_apply_vocabulary("ذات.قيم.اجلب(مفتاح)", m, "HTTP_"),
                         "ذات.قيم.اجلب(مفتاح)")

    def test_library_word_still_applies_when_core_has_no_such_word(self):
        m = types.ModuleType("fake_http2")
        m.HTTP2_FUNCS = {"اجلب_من_الرابط": "fetch"}
        m.HTTP2_PATTERN = r"\.?(اجلب_من_الرابط)\s*\("
        self.assertEqual(_apply_vocabulary("ج.اجلب_من_الرابط(س)", m, "HTTP2_"),
                         "ج.fetch(س)")

if __name__ == "__main__":
    unittest.main()
